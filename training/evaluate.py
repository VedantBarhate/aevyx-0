"""Evaluate saved Aevyx-0 checkpoints with token-weighted metrics."""
import argparse
import json
from collections.abc import Iterable
from pathlib import Path
from time import perf_counter
from typing import Any

import torch
from torch import Tensor
from torch.utils.data import DataLoader

from aevyx.checkpoint import CHECKPOINTS, load_checkpoint, write_json
from aevyx.config import DEFAULT_CONFIG, SPLITS, load_config
from aevyx.model import AevyxModel
from aevyx.tokenizer import CharacterTokenizer
from scripts.prepare_dataset import PROCESSED, file_hash
from training.dataset import NextCharacterDataset
from training.metrics import TokenMetrics, cross_entropy, tensor_range


def load_split(config: dict[str, Any], split: str,
               directory: Path = PROCESSED) -> tuple[NextCharacterDataset, str]:
    """Load a Stage 1 split after checking its saved provenance."""
    if split not in SPLITS:
        raise ValueError(f"Unknown dataset split {split!r}")
    try:
        metadata = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
        data_path = directory / f"{split}.txt"
        vocab_path = directory / "tokenizer.json"
        digest = file_hash(data_path)
        if digest != metadata["sha256"][split] or file_hash(vocab_path) != metadata["sha256"]["tokenizer"]:
            raise ValueError(f"Stage 1 artifact hash mismatch for {split} or tokenizer")
        tokenizer = CharacterTokenizer.load(vocab_path)
        dataset = NextCharacterDataset.from_file(
            data_path, tokenizer, config["model"]["context_length"], config["dataset"]["stride"],
        )
    except FileNotFoundError as exc:
        raise ValueError("Stage 1 artifacts are missing. Run scripts.generate_corpus and scripts.prepare_dataset.") from exc
    return dataset, digest


@torch.inference_mode()
def evaluate(model: AevyxModel, batches: Iterable[tuple[Tensor, Tensor]], *,
             diagnostics: bool = False, check_last: bool = False) -> dict[str, Any]:
    """Evaluate all tokens, optionally recording tensor ranges from the first batch."""
    model.eval()
    start = perf_counter()
    metrics = TokenMetrics()
    ranges = {}
    max_error = None

    def observe(name: str, tensor: Tensor) -> None:
        ranges[name] = tensor_range(tensor)

    for index, (inputs, targets) in enumerate(batches):
        logits = model(inputs, observe=observe if diagnostics and index == 0 else None)
        metrics.update(float(cross_entropy(logits, targets)), logits, targets)
        if check_last and index == 0:
            max_error = 0.0
            for batch in (1, inputs.shape[0]):
                for length in range(1, inputs.shape[1] + 1):
                    embeddings = model.embed(inputs[:batch, :length])
                    reference = model.forward_embeddings(embeddings)[:, -1]
                    optimized = model.forward_last_embeddings(embeddings)
                    torch.testing.assert_close(optimized, reference, rtol=1e-5, atol=1e-5)
                    max_error = max(max_error, float((reference - optimized).abs().max()))
    return {**metrics.result(), "seconds": perf_counter() - start,
            "diagnostics": ranges, "last_position_max_abs_error": max_error}


def main() -> None:
    """Evaluate a local checkpoint on a selected corpus split."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINTS / "aevyx0_best.pt")
    parser.add_argument("--split", choices=SPLITS, default="validation")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    config = load_config(args.config)
    torch.set_num_threads(config["training"]["cpu_threads"])
    model, state = load_checkpoint(args.checkpoint, config["model"])
    dataset, digest = load_split(config, args.split)
    if state["dataset_hashes"].get(args.split) != digest:
        raise ValueError("Evaluation split does not match the checkpoint dataset identity")
    if state["config"]["dataset"]["stride"] != config["dataset"]["stride"]:
        raise ValueError("Evaluation stride differs from the checkpoint configuration")
    results = evaluate(model, DataLoader(dataset, batch_size=config["training"]["batch_size"]),
                       diagnostics=True, check_last=True)
    results.update(split=args.split, windows=len(dataset), dataset_sha256=digest,
                   checkpoint_sha256=file_hash(args.checkpoint), checkpoint_epoch=state["epoch"])
    if args.output:
        write_json(args.output, results)
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
