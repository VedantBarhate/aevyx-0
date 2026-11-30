"""Train Aevyx-0 on CPU and select checkpoints by validation loss."""
import argparse
import json
import math
from pathlib import Path
from time import perf_counter
from typing import Any

import torch
from torch.nn.utils import clip_grad_norm_
from torch.utils.data import DataLoader, Dataset, Subset

from aevyx.checkpoint import CHECKPOINTS, load_checkpoint, save_checkpoint, software_versions, write_json
from aevyx.config import DEFAULT_CONFIG, ROOT, load_config
from aevyx.model import AevyxModel, build_model
from scripts.prepare_dataset import PROCESSED
from training.evaluate import evaluate, load_split
from training.metrics import TokenMetrics, cross_entropy, peak_memory_bytes, tensor_range
from training.regularization import TENSORS, range_penalty


def make_optimizer(model: AevyxModel, settings: dict[str, Any]) -> torch.optim.AdamW:
    """Build the configured plaintext-training optimizer."""
    if settings["optimizer"].lower() != "adamw" or settings["loss"] != "cross-entropy":
        raise ValueError("Training requires AdamW and cross-entropy")
    return torch.optim.AdamW(model.parameters(), lr=settings["learning_rate"],
                             weight_decay=settings["weight_decay"])


def train_epoch(model: AevyxModel, batches: DataLoader, optimizer: torch.optim.Optimizer,
                clip: float, *, diagnostics: bool = False, strength: float = 0,
                thresholds: dict[str, float] | None = None) -> dict[str, Any]:
    """Run one epoch and reject non-finite loss or gradients before each update."""
    model.train()
    metrics = TokenMetrics()
    ranges = {}
    norm_sum = norm_max = 0.0
    clipped = steps = windows = 0
    penalty_total = 0.0
    tensors = {}
    if (not math.isfinite(strength) or strength < 0 or
        (strength and (not thresholds or set(thresholds) - TENSORS or
                       any(not math.isfinite(v) or v <= 0 for v in thresholds.values())))):
        raise ValueError("Invalid range strength or thresholds")

    def observe(name: str, tensor: torch.Tensor) -> None:
        if strength and name in thresholds:
            tensors[name] = tensor
        if diagnostics and steps == 0:
            ranges[name] = tensor_range(tensor)

    for inputs, targets in batches:
        optimizer.zero_grad(set_to_none=True)
        logits = model(inputs, observe=observe if strength or (diagnostics and steps == 0) else None)
        loss = cross_entropy(logits, targets)
        metrics.update(float(loss.detach()), logits, targets)
        if strength:
            penalty = range_penalty(tensors, thresholds)
            weighted = strength * penalty
            if not bool(torch.isfinite(weighted + loss)):
                raise FloatingPointError("Non-finite regularized objective")
            penalty_total += float(penalty.detach()) * targets.numel()
            loss = loss + weighted
            tensors.clear()
        loss.backward()
        try:
            norm = float(clip_grad_norm_(model.parameters(), clip, error_if_nonfinite=True))
        except RuntimeError as exc:
            raise FloatingPointError(f"Non-finite gradient norm at epoch step {steps + 1}") from exc
        optimizer.step()
        norm_sum += norm
        norm_max = max(norm_max, norm)
        clipped += int(norm > clip)
        steps += 1
        windows += inputs.shape[0]
    result = metrics.result()
    mean_penalty = penalty_total / metrics.tokens
    return {**result, "range_penalty": mean_penalty,
            "regularization_loss": strength * mean_penalty,
            "training_objective": result["loss"] + strength * mean_penalty,
            "steps": steps, "windows": windows, "diagnostics": ranges,
            "gradient_norm_mean": norm_sum / steps, "gradient_norm_max": norm_max,
            "clipped_steps": clipped}


def train(config: dict[str, Any], training: Dataset, validation: Dataset, *,
          dataset_hashes: dict[str, str], run_dir: Path, checkpoint_dir: Path,
          resume: bool = False, diagnostics: bool = True) -> dict[str, Any]:
    """Train or resume from the last complete epoch in this run."""
    settings = config["training"]
    torch.set_num_threads(settings["cpu_threads"])
    seed = config["reproducibility"]["seed"]
    generator = torch.Generator().manual_seed(seed)
    best_path = checkpoint_dir / "aevyx0_best.pt"
    last_path = checkpoint_dir / "aevyx0_last.pt"
    history_path = run_dir / "history.json"
    validation_loader = DataLoader(validation, batch_size=settings["batch_size"])
    training_loader = DataLoader(training, batch_size=settings["batch_size"], shuffle=True,
                                 generator=generator)
    if resume:
        model, state = load_checkpoint(last_path, config["model"])
        old_config = state["config"]
        comparable = {key: value for key, value in settings.items() if key != "epochs"}
        old_settings = {key: value for key, value in old_config["training"].items() if key != "epochs"}
        if (comparable != old_settings or config["dataset"] != old_config["dataset"]
                or config["reproducibility"] != old_config["reproducibility"]
                or dataset_hashes != state["dataset_hashes"]
                or [len(training), len(validation)] != state["window_counts"]
                or settings["epochs"] < state["epoch"]):
            raise ValueError("Resume requires matching training, dataset and seed settings")
        optimizer = make_optimizer(model, settings)
        optimizer.load_state_dict(state["optimizer"])
        generator.set_state(state["shuffle_rng"])
        torch.random.set_rng_state(state["torch_rng"])
        history = state["history"]
        history["config"] = config
        history["resume_software"] = software_versions()
        first_epoch = state["epoch"] + 1
        step = state["global_step"]
        best, best_epoch = state["best_validation_loss"], state["best_epoch"]
        plateau_reference, stale = state["plateau_reference"], state["stale_epochs"]
        if state["epoch"] == best_epoch:
            save_checkpoint(best_path, model, optimizer, state)
        elif not best_path.is_file():
            raise FileNotFoundError(f"Missing selected best checkpoint {best_path}")
    else:
        if last_path.exists() or best_path.exists() or history_path.exists():
            raise FileExistsError("Run artifacts already exist. Use --resume or choose new output directories.")
        model = build_model(config["model"], seed=seed)
        optimizer = make_optimizer(model, settings)
        torch.manual_seed(seed)
        first_epoch, step, best_epoch, stale = 1, 0, 0, 0
        best = plateau_reference = math.inf
        history = dict(
            config=config, software=software_versions(), dataset_hashes=dataset_hashes,
            training_windows=len(training), validation_windows=len(validation), epochs=[],
        )
        baseline_start = perf_counter()
        history["initial_training"] = evaluate(
            model, DataLoader(training, batch_size=settings["batch_size"]), diagnostics=diagnostics,
        )
        history["initial_validation"] = evaluate(
            model, validation_loader, diagnostics=diagnostics, check_last=diagnostics,
        )
        history["baseline_seconds"] = perf_counter() - baseline_start

    for epoch in range(first_epoch, settings["epochs"] + 1):
        if stale >= settings["early_stopping_patience"]:
            break
        start = perf_counter()
        trained = train_epoch(model, training_loader, optimizer, settings["gradient_clip_norm"],
                              diagnostics=diagnostics, strength=settings.get("range_strength", 0),
                              thresholds=settings.get("range_thresholds"))
        validated = evaluate(model, validation_loader, diagnostics=diagnostics)
        step += trained["steps"]
        loss = validated["loss"]
        is_best = loss < best
        if is_best:
            best, best_epoch = loss, epoch
        if loss < plateau_reference - settings["minimum_improvement"]:
            plateau_reference, stale = loss, 0
        else:
            stale += 1
        row = dict(
            epoch=epoch, global_step=step, training=trained, validation=validated,
            learning_rate=optimizer.param_groups[0]["lr"], seconds=perf_counter() - start,
            peak_process_memory_bytes=peak_memory_bytes(),
            weights={name: tensor_range(value) for name, value in model.named_parameters()},
        )
        history["epochs"].append(row)
        history.update(
            best_epoch=best_epoch, best_validation_loss=best, optimizer_steps=step,
            windows_processed=sum(item["training"]["windows"] for item in history["epochs"]),
            training_seconds=sum(item["seconds"] for item in history["epochs"]),
            status=("early_stopped" if stale >= settings["early_stopping_patience"]
                    else "complete" if epoch == settings["epochs"] else "in_progress"),
        )
        state = dict(
            epoch=epoch, global_step=step, best_validation_loss=best, best_epoch=best_epoch,
            config=config, dataset_hashes=dataset_hashes, window_counts=[len(training), len(validation)],
            shuffle_rng=generator.get_state(), stale_epochs=stale,
            plateau_reference=plateau_reference, history=history,
        )
        save_checkpoint(last_path, model, optimizer, state)
        if is_best:
            save_checkpoint(best_path, model, optimizer, state)
        write_json(history_path, history)
        print(f"Epoch {epoch}: train {trained['loss']:.6f}, validation {loss:.6f}, "
              f"steps {step}, {row['seconds']:.2f}s", flush=True)
    if resume:
        write_json(history_path, history)
    return history


def main() -> None:
    """Train using the full corpus or the deterministic smoke subsets."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--checkpoint-dir", type=Path)
    parser.add_argument("--no-diagnostics", action="store_true")
    args = parser.parse_args()
    if args.epochs is not None and args.epochs < 1:
        parser.error("--epochs must be positive")
    config = load_config(args.config)
    settings = config["training"]
    mode = "smoke" if args.smoke else "full"
    if args.smoke:
        settings["epochs"] = settings["smoke_epochs"]
    if args.epochs is not None:
        settings["epochs"] = args.epochs
    training, train_hash = load_split(config, "train")
    validation, val_hash = load_split(config, "validation")
    metadata = json.loads((PROCESSED / "metadata.json").read_text(encoding="utf-8"))
    hashes = dict(train=train_hash, validation=val_hash, test=metadata["sha256"]["test"])
    if args.smoke:
        training = Subset(training, range(min(len(training), settings["smoke_training_windows"])))
        validation = Subset(validation, range(min(len(validation), settings["smoke_validation_windows"])))
    print(f"{mode}: {len(training):,} training and {len(validation):,} validation windows", flush=True)
    try:
        train(config, training, validation, dataset_hashes=hashes, resume=args.resume,
              run_dir=args.run_dir or ROOT / "runs" / mode,
              checkpoint_dir=args.checkpoint_dir or (CHECKPOINTS / "smoke" if args.smoke else CHECKPOINTS),
              diagnostics=not args.no_diagnostics)
    except KeyboardInterrupt:
        raise SystemExit("Interrupted. Use --resume to restart from the last completed epoch, if available.")


if __name__ == "__main__":
    main()
