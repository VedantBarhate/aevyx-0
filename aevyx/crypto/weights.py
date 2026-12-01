"""Safe, split inference bundles and independent Float64 graph."""

import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from aevyx.config import ROOT
from aevyx.tokenizer import CharacterTokenizer
from experiments.crypto.model_fixtures import CHECKPOINT, CHECKPOINT_SHA, sha

DIRECTORY = ROOT / "runs/stage_05/weights"
LAYERS = dict(
    q=(8, 8), k=(8, 8), v=(8, 8), o=(8, 8), up=(8, 16), down=(16, 8), head=(8, 32)
)
SHAPES = {
    key + suffix: shape if suffix == "w" else (shape[1],)
    for key, shape in LAYERS.items()
    for suffix in ("w", "b")
}
CLIENT = {"tokens": (32, 8), "positions": (16, 8)}
DERIVED = {k: v for k, v in SHAPES.items() if k not in {"downw", "downb", "headb"}}
DERIVED.update(fusedw=(16, 32), fusedb=(32,))


def derive(weights: dict) -> dict:
    """Fold attention scaling, polynomial scaling, and the final affine pair."""
    out = {k: weights[k] for k in DERIVED if not k.startswith("fused")}
    for suffix in ("w", "b"):
        out["q" + suffix] = weights["q" + suffix] / (16 * np.sqrt(8))
        out["up" + suffix] = weights["up" + suffix] / 8
    out["fusedw"] = 8 * (weights["downw"] @ weights["headw"])
    out["fusedb"] = weights["downb"] @ weights["headw"] + weights["headb"]
    return out


def export(directory: Path = DIRECTORY) -> dict:
    """Verify the frozen checkpoint and write independent numerical bundles."""
    from aevyx.checkpoint import load_checkpoint, tokenizer_identity
    from aevyx.config import load_config

    if sha(CHECKPOINT) != CHECKPOINT_SHA:
        raise ValueError("Frozen checkpoint identity mismatch")
    model, state = load_checkpoint(CHECKPOINT, load_config()["model"])
    attention = model.block.attention
    layers = dict(
        q=attention.query,
        k=attention.key,
        v=attention.value,
        o=attention.output,
        up=model.block.expand,
        down=model.block.contract,
        head=model.head,
    )
    original = {}
    for name, layer in layers.items():
        original[name + "w"] = layer.weight.detach().double().numpy().T.copy()
        original[name + "b"] = layer.bias.detach().double().numpy().copy()
    embeddings = dict(
        tokens=model.token_embeddings.weight.detach().double().numpy(),
        positions=model.position_embeddings.weight.detach().double().numpy(),
    )
    directory.mkdir(parents=True, exist_ok=True)
    manifest = dict(
        checkpoint=CHECKPOINT_SHA,
        tokenizer=tokenizer_identity(),
        architecture=state["architecture"],
        files={},
        derivation="q weights and bias / (16 sqrt(8)); up / 8; fused = 8 down @ head; bias = down bias @ head + head bias",
    )
    for name, arrays, shapes in (
        ("client", embeddings, CLIENT),
        ("original", original, SHAPES),
        ("evaluator", derive(original), DERIVED),
    ):
        validate(arrays, shapes)
        file = directory / f"{name}.npz"
        np.savez(file, **arrays)
        manifest["files"][name] = sha(file)
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def validate(arrays: dict, shapes: dict) -> None:
    """Enforce exact dimensions, names and finite Float64 values."""
    if set(arrays) != set(shapes) or any(
        arrays[k].shape != shape
        or arrays[k].dtype != np.float64
        or not np.isfinite(arrays[k]).all()
        for k, shape in shapes.items()
    ):
        raise ValueError("Invalid inference weights")


def load_bundle(
    name: str, directory: Path = DIRECTORY, *, identity: str | None = None
) -> dict:
    """Read an explicitly named bundle without pickle."""
    shapes = {"client": CLIENT, "original": SHAPES, "evaluator": DERIVED}[name]
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    path = directory / f"{name}.npz"
    digest = sha(path)
    if (
        manifest["checkpoint"] != CHECKPOINT_SHA
        or manifest["files"][name] != digest
        or (identity is not None and identity != digest)
    ):
        raise ValueError("Inference bundle identity mismatch")
    if name == "client":
        tokenizer = hashlib.sha256(
            json.dumps(
                tuple(CharacterTokenizer().decode([i], False) for i in range(32))
            ).encode()
        ).hexdigest()
        if tokenizer != manifest["tokenizer"]:
            raise ValueError("Embedding tokenizer identity mismatch")
    with np.load(path, allow_pickle=False) as archive:
        arrays = dict(archive)
    validate(arrays, shapes)
    return arrays


def embeddings(prompt: str, bundle: dict, *, timing: dict | None = None) -> np.ndarray:
    """Tokenize and position the most recent sixteen tokens locally."""
    start = perf_counter()
    ids = CharacterTokenizer().encode(prompt, add_bos=True)[-16:]
    tokenized = perf_counter()
    result = bundle["tokens"][ids] + bundle["positions"][: len(ids)]
    if timing is not None:
        timing.update(
            tokenization_seconds=tokenized - start,
            embedding_seconds=perf_counter() - tokenized,
        )
    return result


def reference(x: np.ndarray, weights: dict, *, optimized: bool = False) -> np.ndarray:
    """Evaluate original or fused final-position equations in NumPy."""
    if (
        x.ndim != 2
        or x.shape[1] != 8
        or not 1 <= len(x) <= 16
        or not np.isfinite(x).all()
    ):
        raise ValueError("Expected finite embeddings with shape [1..16, 8]")

    def affine(name, x):
        return x @ weights[name + "w"] + weights[name + "b"]

    scores = affine("k", x) @ affine("q", x[-1])
    if not optimized:
        scores /= np.sqrt(8)
    a = scores @ affine("v", x)
    if not optimized:
        a /= 16
    h = x[-1] + affine("o", a)
    z = affine("up", h)
    if optimized:
        return h @ weights["headw"] + affine("fused", z + z * z)
    return affine("head", h + affine("down", z + 0.125 * z * z))
