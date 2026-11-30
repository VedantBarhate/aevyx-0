"""Run and resume the frozen validation-only Stage 3 sequence."""
import argparse
import json
from copy import deepcopy
from math import log
from pathlib import Path

from torch.utils.data import Subset

from aevyx.baselines.ngram import NGram
from aevyx.checkpoint import write_json
from aevyx.config import ROOT, load_config
from aevyx.diagnostics import margin_analysis
from benchmarks.plaintext_inference import benchmark
from experiments.analyze_ranges import characterize
from experiments.evaluate_generation import evaluate_generation
from experiments.evaluate_ngram import search, validation_log_probabilities
from experiments.protocol import MODELS, ORIGINAL, RUNS, context, load_research_model, record, settings
from scripts.prepare_dataset import file_hash
from training.evaluate import evaluate, load_split
from training.train import train

PHASES = ("ngram", "smoke", "conventional", "ablations", "generation", "screen", "range", "final")


def read(relative: str) -> dict:
    """Read an earlier Stage 3 artifact."""
    return json.loads((RUNS / relative).read_text(encoding="utf-8"))


def fit(name: str, config: dict, *, smoke: bool = False) -> dict:
    """Train in a dedicated namespace and resume a partially completed run."""
    training, train_sha = load_split(config, "train")
    validation, validation_sha = load_split(config, "validation")
    hashes = dict(train=train_sha, validation=validation_sha)
    if smoke:
        training = Subset(training, range(256))
        validation = Subset(validation, range(128))
    directory = MODELS / name
    history_path = RUNS / name / "history.json"
    if history_path.exists():
        history = read(f"{name}/history.json")
        if history["config"] != config or history["dataset_hashes"] != hashes:
            raise ValueError(f"Protocol changed for existing run {name}")
        if history["status"] in {"complete", "early_stopped"}:
            return history
    write_json(directory / "architecture.json", config["model"])
    return train(config, training, validation, dataset_hashes=hashes,
                 run_dir=RUNS/name, checkpoint_dir=directory,
                 resume=(directory / "aevyx0_last.pt").exists())


def ref_config() -> dict:
    """Read the conventional research overlay."""
    return load_config(ROOT/"configs"/"aevyx_ref.yaml")


def range_config(protocol: dict, strength: float, epochs: int) -> dict:
    """Materialize the declared thresholds and budget for an Aevyx-0R run."""
    config = load_config(ROOT/"configs"/"aevyx0_range.yaml")
    config["training"].update(epochs=epochs, range_strength=strength,
                              range_thresholds=protocol["range_thresholds"])
    return config


def best_path(name: str) -> Path:
    """Get the validation-selected checkpoint in a research namespace."""
    return MODELS / name / "aevyx0_best.pt"


def ngram_model() -> NGram:
    """Read the selected count model."""
    return NGram.restore(read("ngram/model.json"))


def main() -> None:
    """Run one phase or the complete resumable protocol after characterization."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=(*PHASES, "all"))
    args = parser.parse_args()
    base, loader, digest = context()
    protocol = settings()
    chosen = PHASES if args.phase == "all" else (args.phase,)
    if not (RUNS / "original" / "benchmark.json").exists():
        raise SystemExit("Run python -m experiments.original first")
    for phase in chosen:
        print(f"Stage 3 {phase}", flush=True)
        if phase == "ngram":
            _, results = search(loader, protocol)
            record("ngram/search.json", {**results, "train_sha256": file_hash(ROOT/"data/processed/train.txt")},
                   digest)
        elif phase == "smoke":
            ref = ref_config()
            ref["training"]["epochs"] = 1
            fit("smoke/ref", ref, smoke=True)
            fit("smoke/range", range_config(protocol, .01, 1), smoke=True)
        elif phase == "conventional":
            ref = ref_config()
            ref["training"]["epochs"] = protocol["full_epochs"]
            fit("conventional", ref)
        elif phase == "ablations":
            budget = protocol["ablation_epochs"]
            stage2 = json.loads((ROOT/"runs/full/history.json").read_text(encoding="utf-8"))
            rows = {"a": stage2["epochs"][budget-1]["validation"]}
            for variant in "bcd":
                config = deepcopy(base)
                config["training"]["epochs"] = budget
                config["model"].update(
                    variant=variant, layer_norm=variant == "d",
                    expected_parameters=1272 if variant == "d" else 1240,
                    attention="scaled causal softmax attention" if variant == "b" else base["model"]["attention"],
                    activation="GELU" if variant == "c" else base["model"]["activation"],
                )
                history = fit(f"ablations/{variant}", config)
                rows[variant] = history["epochs"][budget-1]["validation"]
            rows["e"] = read("conventional/history.json")["epochs"][budget-1]["validation"]
            record("ablations/comparison.json", {"budget": budget, "variants": rows}, digest)
        elif phase == "generation":
            for name, path in (("original", ORIGINAL), ("ngram", None),
                               ("conventional", best_path("conventional"))):
                model = load_research_model(path) if path else ngram_model()
                record(f"generation/{name}.json", {"strategies": evaluate_generation(model, protocol)},
                       digest, path)
        elif phase == "screen":
            rows = []
            for strength in protocol["screen_strengths"]:
                name = f"regularization/screen-{strength:g}"
                history = fit(name, range_config(protocol, strength, protocol["screen_epochs"]))
                checkpoint = best_path(name)
                summary = characterize(load_research_model(checkpoint), loader, protocol)
                record(f"{name}/ranges.json", summary, digest, checkpoint)
                rows.append(dict(strength=strength, loss=history["best_validation_loss"],
                                 logit_p999=summary["fixed"]["logits"]["percentiles"]["99.9"],
                                 margin_p5=summary["margins"]["percentiles"]["5"]))
            control = rows[0]
            eligible = [row for row in rows[1:] if row["loss"] <=
                        control["loss"] * protocol["range_acceptance"]["maximum_loss_ratio"]]
            pick = min(eligible or rows[1:], key=lambda row: (row["logit_p999"], row["loss"]))
            record("regularization/screen.json", {"grid": rows, "selected_strength": pick["strength"],
                                                 "within_screen_loss_gate": bool(eligible)}, digest)
        elif phase == "range":
            strength = read("regularization/screen.json")["selected_strength"]
            fit("regularization/selected", range_config(protocol, strength, protocol["full_epochs"]))
        else:
            final(loader, digest, protocol)


def final(loader, digest: str, protocol: dict) -> None:
    """Compare the four trained models and apply the frozen range gates."""
    comparisons = {"uniform": dict(validation=dict(loss=log(32), accuracy=1/32,
                                                       perplexity=32, bits_per_character=5))}
    for name, path in (("original", ORIGINAL), ("ngram", None),
                       ("conventional", best_path("conventional")),
                       ("range", best_path("regularization/selected"))):
        model = load_research_model(path) if path else ngram_model()
        if name == "range":
            record("generation/range.json", {"strategies": evaluate_generation(model, protocol)}, digest, path)
        generation = read(f"generation/{name}.json")["strategies"]["greedy"]["metrics"]
        speed = benchmark(model)
        record(f"benchmarks/{name}.json", speed, digest, path)
        validation = evaluate(model, loader) if path else read("ngram/search.json")["selected"]
        diagnostics = characterize(model, loader, protocol) if path else None
        if diagnostics:
            record(f"numerical_ranges/{name}.json", diagnostics, digest, path)
        margins = diagnostics["margins"] if diagnostics else margin_analysis(
            validation_log_probabilities(model, loader), protocol["perturbation_scales"], 42,
        )
        if not path:
            record("ngram/margins.json", {"margins": margins}, digest, RUNS/"ngram/model.json")
        comparisons[name] = dict(
            validation=validation, generation=generation, benchmark=speed,
            checkpoint=str(path.relative_to(ROOT)) if path else None,
            checkpoint_sha256=file_hash(path) if path else None,
            parameters=sum(p.numel() for p in model.parameters()) if path else None,
            model_storage_bytes=path.stat().st_size if path else read("ngram/search.json")["model_storage_bytes"],
            fixed_ranges=diagnostics["fixed"] if diagnostics else None,
            margins=margins,
        )
    a, r = comparisons["original"], comparisons["range"]
    rules = protocol["range_acceptance"]
    def percentile(row, field, key):
        return row[field]["logits"]["percentiles"][key] if field == "fixed_ranges" else row[field]["percentiles"][key]
    checks = dict(
        loss=r["validation"]["loss"] <= a["validation"]["loss"] * rules["maximum_loss_ratio"],
        logit_p999=percentile(r, "fixed_ranges", "99.9") <=
        percentile(a, "fixed_ranges", "99.9") * rules["maximum_logit_p999_ratio"],
        margin_p5=percentile(r, "margins", "5") >=
        percentile(a, "margins", "5") * rules["minimum_margin_p5_ratio"],
        finite=all(stats["nonfinite"] == 0 for stats in r["fixed_ranges"].values()),
        known_words=r["generation"]["known_word_ratio"] >=
        a["generation"]["known_word_ratio"] - rules["maximum_known_word_drop"],
        repeated_words=r["generation"]["repeated_word_rate"] <=
        a["generation"]["repeated_word_rate"] + rules["maximum_repeated_word_increase"],
        eos=r["generation"]["eos_rate"] >= a["generation"]["eos_rate"] - rules["maximum_eos_drop"],
    )
    selected = "range" if all(checks.values()) else "original"
    record("final_comparison/results.json", {"models": comparisons, "checks": checks,
                                             "selected": selected}, digest)
    print(f"Selected {selected}: {checks}", flush=True)


if __name__ == "__main__":
    main()
