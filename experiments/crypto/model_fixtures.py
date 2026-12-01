"""Trusted Float64 Aevyx-0R fixture extraction."""
import hashlib
import sys
from typing import Any

import numpy as np

from aevyx.config import ROOT

CHECKPOINT = ROOT / "checkpoints/stage_03/regularization/selected/aevyx0_best.pt"
CHECKPOINT_SHA = "59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7"
VALIDATION = ROOT / "data/processed/validation.txt"
VALIDATION_SHA = "afeb07d41e97c2874e663306c33ed4356d3f5aa337c239e19dca7503b336680d"


def sha(path) -> str:
    """Hash bytes without modifying their source."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixtures(contexts: list[int], seed: int) -> tuple[list[dict[str, Any]], np.ndarray, dict]:
    """Capture representative inputs independently of the evaluator."""
    import torch

    from aevyx.checkpoint import load_checkpoint
    from aevyx.config import load_config
    from aevyx.tokenizer import CharacterTokenizer

    if sha(CHECKPOINT) != CHECKPOINT_SHA or sha(VALIDATION) != VALIDATION_SHA:
        raise ValueError("Selected checkpoint or validation data identity changed")
    torch.set_num_threads(4)
    model, _ = load_checkpoint(CHECKPOINT, load_config()["model"])
    model.double()
    tokenizer = CharacterTokenizer()
    sentence = next(x for x in VALIDATION.read_text(encoding="utf-8").splitlines() if len(x) >= 16)
    ids = tokenizer.encode(sentence, add_bos=True)
    layers = dict(query=model.block.attention.query, key=model.block.attention.key,
                  value=model.block.attention.value, attention_output=model.block.attention.output,
                  expansion=model.block.expand, contraction=model.block.contract, head=model.head)
    names = dict(query="combined_embeddings", key="combined_embeddings", value="combined_embeddings",
                 attention_output="attention_aggregation", expansion="attention_residual",
                 contraction="polynomial_activation", head="feed_forward_residual")
    cases = []
    rng = np.random.default_rng(seed)
    with torch.inference_mode():
        for length in contexts:
            observed = {}
            model(torch.tensor([ids[:length]]), observe=lambda n, x: observed.update({n: x[0].numpy().copy()}))
            for name, layer in layers.items():
                weight = layer.weight.detach().numpy().T.copy()
                bias = layer.bias.detach().numpy().copy()
                cases.append(dict(name=name, fixture="validation", context=length,
                                  x=observed[names[name]][-1], w=weight, b=bias))
                if length == contexts[-1]:
                    cases.append(dict(name=name, fixture="synthetic_stress", context=None,
                                      x=rng.uniform(-16, 16, size=weight.shape[0]), w=weight, b=bias))
            cases.append(dict(name="polynomial", fixture="validation", context=length,
                              x=observed["feed_forward_pre_activation"][-1]))
    cases.append(dict(name="polynomial", fixture="synthetic_stress", context=None,
                      x=np.array([-20., -16., -12., 0., 12., 16., 20.])))
    digest = hashlib.sha256()
    for case in cases:
        digest.update(str((case["name"], case["fixture"], case["context"])).encode())
        for key in ("x", "w", "b"):
            if key in case:
                digest.update(np.asarray(case[key], dtype="<f8").tobytes())
    return cases, observed["combined_embeddings"], dict(
        checkpoint_sha256=CHECKPOINT_SHA, validation_sha256=VALIDATION_SHA,
        sentence_selection="First validation line of at least 16 characters, BOS-prefixed",
        input_precision="Float64", contexts=contexts, seed=seed, fixture_sha256=digest.hexdigest(),
    )


if __name__ == "__main__":
    from experiments.crypto.compare_profiles import main

    main(["--section", "model_fixtures", *sys.argv[1:]])
