"""Summarize Stage 7.3 measured results without launching native computation."""

import json

from experiments.crypto.stage73 import ROOT, save


def main():
    results = {}
    for group, name in (
        ("discrete_selector", "native"),
        ("discrete_selector", "resources"),
        ("public_discrete", "comparison"),
        ("conversion", "native"),
        ("conversion", "resources"),
        ("fixture_conversion", "native"),
        ("fixture_conversion", "resources"),
        ("decomposition", "native"),
        ("decomposition", "resources"),
        ("decomposition_guarded_attempt", "resources"),
        ("decomposition_guarded_attempt", "status"),
        ("decomposition_arbitrary", "native"),
        ("decomposition_arbitrary", "resources"),
        ("hybrid_fixture", "native"),
        ("hybrid_fixture", "resources"),
        ("fixed_point/native_arithmetic", "native"),
        ("fixed_point/native_arithmetic", "resources"),
    ):
        file = ROOT / group / (name + ".json")
        if file.exists():
            results[group + "/" + name] = json.loads(file.read_text(encoding="utf-8"))
    save(ROOT / "benchmarks" / "summary.json", results)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
