"""Guard exact Stage 7.6 projection and attention component trials."""

import argparse
import json
import os
import tempfile
from pathlib import Path

from experiments.crypto.integer_width_analysis import save
from experiments.crypto.openfhe_recovery import invoke, mark
from benchmarks.radix_transformer import counts
from experiments.crypto.stage75 import ROOT as STAGE75, fixture

ROOT = Path("runs/stage_07_6")


def summarize():
    profiles = {}
    for threads in (4, 8):
        query = json.loads((ROOT / f"mixed-query-{threads}.json").read_text())
        attention = json.loads((ROOT / f"mixed-dot-{threads}.json").read_text())
        prior = json.loads((STAGE75 / f"arithmetic_{threads}_results.json").read_text())
        if not query["exact"] or not attention["exact"]:
            raise ValueError("The matched native profile did not pass")
        micro = prior["arithmetic_seconds"]
        rounding = attention["rounding_seconds"] / attention["rounding_cases"]
        profiles[str(threads)] = {}
        for length in range(1, 17):
            schedule = counts(length)
            forecast = (
                schedule["affine_scalar_multiplies"] / 64 * query["seconds"]
                + length * (attention["dot_seconds"] + attention["weighted_seconds"])
                + 7 * length * micro["multiply"]
                + 16 * micro["square"]
                + (8 * (length - 1) + 32) * micro["add"]
                + (16 - length) * rounding
            )
            profiles[str(threads)][str(length)] = dict(
                schedule, forward_seconds=forecast
            )
    save(ROOT / "projection.json", {"projection_only": True, "profiles": profiles})
    return profiles


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "profile", choices=("sequential", "batched", "mixed"), nargs="?"
    )
    parser.add_argument("phase", choices=("query", "dot"), nargs="?")
    parser.add_argument("threads", type=int, choices=(4, 8), nargs="?")
    parser.add_argument("--summarize", action="store_true")
    args = parser.parse_args()
    if args.summarize:
        summarize()
        return
    if None in (args.profile, args.phase, args.threads):
        parser.error("profile, phase and threads are required for native trials")
    name = f"{args.profile}-{args.phase}-{args.threads}"
    os.environ["RAYON_NUM_THREADS"] = str(args.threads)
    ROOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="aevyx-mixed-") as temp:
        folder = Path(temp)
        case = folder / "fixture.json"
        save(case, fixture())
        mark(folder, name)
        try:
            payload, resources = invoke(
                name,
                folder,
                command=[
                    str((ROOT / "mixed_probe").resolve()),
                    str(case),
                    args.profile,
                    args.phase,
                ],
                telemetry=ROOT / f"{name}-status.json",
            )
        except (OSError, RuntimeError) as exc:
            save(ROOT / f"{name}.json", {"error": str(exc), "exact": False})
            raise
        result = dict(json.loads(payload), resources=resources, threads=args.threads)
        save(ROOT / f"{name}.json", result)
        print(json.dumps(result))


if __name__ == "__main__":
    main()
