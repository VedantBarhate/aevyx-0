"""Certify a partitioned model bound and screen a CKKS-only sign approximation."""

import json
from pathlib import Path

from aevyx.crypto.weights import load_bundle
from experiments.crypto.selection_bounds import conditioned_full_window


def main():
    original = conditioned_full_window(
        load_bundle("client"), load_bundle("original"), partitions=4
    )
    rows = []
    for width in (128, original["eligible_difference"]):
        for margin in (0.00423639, 0.001, 0.0001):
            # Normalize to [-1, 1]. Each cubic contracts neighborhoods of +/-1.
            value = margin / width
            iterations = 0
            while value < 0.98:
                value = value * (3 - value * value) / 2
                iterations += 1
            rows.append(
                dict(
                    half_range=width,
                    margin=margin,
                    rounds=iterations,
                    ideal_multiplication_layers=2 * iterations,
                )
            )
    output = dict(
        full_window_partitioned=original,
        partitions_per_last_token=4,
        composed_cubic=rows,
        approximation="Ideal arithmetic; no CKKS noise or refresh cost.",
    )
    path = Path("runs/stage_07_2/comparison_domain/analytical.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output))


if __name__ == "__main__":
    main()
