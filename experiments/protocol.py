"""Stage 3 paths, validation context, and provenance."""
import json
import os
import platform
from pathlib import Path
from typing import Any

import torch
import yaml
from torch.utils.data import DataLoader

from aevyx.checkpoint import CHECKPOINTS, load_checkpoint, software_versions, write_json
from aevyx.config import ROOT, load_config
from aevyx.model import AevyxModel
from scripts.prepare_dataset import file_hash
from training.evaluate import load_split

RUNS = ROOT / "runs" / "stage_03"
MODELS = CHECKPOINTS / "stage_03"
ORIGINAL = CHECKPOINTS / "stage_02" / "aevyx0_best.pt"
ORIGINAL_SHA = "305900ac0bfe34f7422eb6def1358e2e72550875cfeb4e1e3c31f51190176301"


def settings() -> dict[str, Any]:
    """Read the frozen research protocol."""
    return yaml.safe_load((ROOT / "configs" / "stage_03.yaml").read_text(encoding="utf-8"))


def context() -> tuple[dict[str, Any], DataLoader, str]:
    """Set CPU threads and open the verified validation dataset."""
    config = load_config()
    torch.set_num_threads(config["training"]["cpu_threads"])
    dataset, digest = load_split(config, "validation")
    return config, DataLoader(dataset, batch_size=config["training"]["batch_size"]), digest


def load_research_model(path: Path) -> AevyxModel:
    """Load a saved experiment using its materialized architecture manifest."""
    if path == ORIGINAL:
        if file_hash(path) != ORIGINAL_SHA:
            raise ValueError("Preserved Stage 2 checkpoint hash mismatch")
        return load_checkpoint(path, load_config()["model"])[0]
    architecture = json.loads((path.parent / "architecture.json").read_text(encoding="utf-8"))
    return load_checkpoint(path, architecture)[0]


def record(path: str, results: dict[str, Any], digest: str,
           checkpoint: Path | None = None) -> None:
    """Save results with common protocol, environment, and checkpoint identity."""
    write_json(RUNS / path, dict(
        protocol=settings(), software=software_versions(), processor=platform.processor(),
        logical_cpus=os.cpu_count(), cpu_threads=torch.get_num_threads(), validation_sha256=digest,
        checkpoint=str(checkpoint.relative_to(ROOT)) if checkpoint else None,
        checkpoint_sha256=file_hash(checkpoint) if checkpoint else None, **results,
    ))
