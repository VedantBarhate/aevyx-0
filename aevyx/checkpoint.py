"""Atomic local artifacts and restricted CPU checkpoint restoration."""
import hashlib
import json
import os
import platform
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, BinaryIO
from zipfile import is_zipfile

import numpy
import torch
import yaml

from aevyx.config import ROOT
from aevyx.model import AevyxModel, build_model
from aevyx.tokenizer import VOCABULARY

CHECKPOINTS = ROOT / "checkpoints"


def tokenizer_identity() -> str:
    """Hash the canonical fixed token ID mapping."""
    return hashlib.sha256(json.dumps(VOCABULARY).encode("utf-8")).hexdigest()


def software_versions() -> dict[str, str]:
    """Identify the runtime used to write an artifact."""
    return dict(
        platform=platform.platform(), python=platform.python_version(),
        torch=str(torch.__version__), numpy=numpy.__version__, pyyaml=yaml.__version__,
    )


def _write_atomic(path: Path, writer: Callable[[BinaryIO], None]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            writer(output)
            output.flush()
            output.close()
            os.replace(temporary, path)
        finally:
            output.close()
            temporary.unlink(missing_ok=True)


def save_checkpoint(path: Path, model: AevyxModel, optimizer: torch.optim.Optimizer,
                    training_state: dict[str, Any]) -> None:
    """Persist model, optimizer and training state in one atomic replacement."""
    payload = {
        **training_state, "format_version": 1, "architecture": model.architecture,
        "model": model.state_dict(), "optimizer": optimizer.state_dict(),
        "tokenizer_sha256": tokenizer_identity(), "software": software_versions(),
        "torch_rng": torch.random.get_rng_state(),
    }
    _write_atomic(path, lambda output: torch.save(payload, output))


def load_checkpoint(path: Path, architecture: dict[str, Any]) -> tuple[AevyxModel, dict[str, Any]]:
    """Restore a compatible local checkpoint on CPU using weights-only loading."""
    with path.open("rb") as source:
        if not is_zipfile(source):
            raise ValueError(f"Checkpoint {path} must use the current PyTorch ZIP format")
        source.seek(0)
        payload = torch.load(source, map_location="cpu", weights_only=True)
    if not isinstance(payload, dict) or payload.get("format_version") != 1:
        raise ValueError(f"Unsupported checkpoint format in {path}")
    model = build_model(architecture)
    if payload.get("architecture") != model.architecture:
        raise ValueError("Checkpoint architecture does not match the requested configuration")
    if payload.get("tokenizer_sha256") != tokenizer_identity():
        raise ValueError("Checkpoint tokenizer vocabulary does not match Aevyx-0")
    model.load_state_dict(payload["model"])
    return model.eval(), payload


def write_json(path: Path, value: dict[str, Any]) -> None:
    """Atomically write strict JSON containing only finite numeric values."""
    content = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode("utf-8")
    _write_atomic(path, lambda output: output.write(content))
