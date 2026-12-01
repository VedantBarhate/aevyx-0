"""Summarize collected Stage 7.2 measurements without running native work."""

import json
from pathlib import Path

ROOT = Path("runs/stage_07_2")


def read(name):
    path = ROOT / (name + ".json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def main():
    measurements = {}
    for label, record, resources in (
        (
            "four-candidate dominance",
            "pairwise_dominance/4-lean",
            "pairwise_dominance/4-lean-resources",
        ),
        (
            "eight-candidate composition",
            "pairwise_dominance/8-lean",
            "pairwise_dominance/8-lean-resources",
        ),
        (
            "four-candidate rank-count",
            "pairwise_dominance/4-lean-rank",
            "pairwise_dominance/4-lean-rank-resources",
        ),
        (
            "larger signed domain",
            "comparison_domain/native",
            "comparison_domain/resources",
        ),
        ("encrypted tournament", "tournament/native", "tournament/resources"),
    ):
        native, resource = read(record), read(resources)
        measurements[label] = dict(native=native, resources=resource)
    comparison = read("pairwise_dominance/4-lean")
    if comparison and comparison["passed"]:
        seconds = sum(
            t
            for name, t in comparison["seconds"].items()
            if name.startswith("compare-")
        )
        measurements["four-slot full vocabulary projection"] = dict(
            batches=117, seconds=117 * seconds / 2, native_full_width_measured=False
        )
    output = ROOT / "benchmarks" / "summary.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(measurements, indent=2, allow_nan=False) + "\n"
    output.write_text(data, encoding="utf-8")
    print(data, end="")


if __name__ == "__main__":
    main()
