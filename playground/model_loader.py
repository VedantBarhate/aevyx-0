"""Frozen artifact identities and trusted local loading."""

from pathlib import Path
from time import perf_counter

from aevyx.config import ROOT, load_config
from aevyx.research_wire import fingerprint

CHECKPOINT = ROOT / "checkpoints/stage_03/regularization/selected/aevyx0_best.pt"
Q16_ARCHIVE = ROOT / "runs/stage_07_4/model.json"
CHECKPOINT_SHA = "59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7"
Q16_SHA = "e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94"


def identity(path: Path, expected: str):
    if not path.is_file():
        raise FileNotFoundError(f"Missing frozen artifact at {path}. Obtain the original matching file and retry.")
    actual = fingerprint(path)
    if actual != expected:
        raise ValueError(f"Frozen artifact SHA-256 mismatch at {path}. Restore the matching original file.")
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": actual}


def load_model(path=CHECKPOINT):
    from aevyx.checkpoint import load_checkpoint

    start = perf_counter()
    verified = identity(path, CHECKPOINT_SHA)
    model, _ = load_checkpoint(path, load_config()["model"])
    model.eval()
    return model, dict(
        verified, architecture=model.architecture,
        parameters=sum(parameter.numel() for parameter in model.parameters() if parameter.requires_grad),
        tensors={name: {"shape": list(value.shape), "parameters": value.numel()}
                 for name, value in model.named_parameters()},
        load_seconds=perf_counter() - start,
    )
