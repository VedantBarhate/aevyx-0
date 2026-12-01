"""Quantization-only selector screening on the preserved 47 public fixtures."""

import json
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path

from experiments.crypto.model_logit_fixtures import ELIGIBLE

ROOT = Path("runs/stage_07_1")


def screen(records, modulus, scale):
    counts = {}
    for row in records:
        logits = [Fraction(x) for x in row["logits"]]
        stats = counts.setdefault(row["group"], Counter())
        wins = Counter()
        pair_winners = {}
        wrap = 0
        wrong = 0
        for i, j in combinations(ELIGIBLE, 2):
            raw = round((logits[i] - logits[j]) * scale)
            wrap += not -modulus // 2 <= raw < modulus // 2
            signed = (raw + modulus // 2) % modulus - modulus // 2
            winner = i if signed >= 0 else j
            wrong += winner != (i if logits[i] >= logits[j] else j)
            pair_winners[i, j] = winner
            wins[winner] += 1
        champions = [i for i in ELIGIBLE if wins[i] == len(ELIGIBLE) - 1]
        group = list(ELIGIBLE)
        while len(group) > 1:
            group = [
                pair_winners[tuple(sorted((i, j)))]
                for i, j in zip(group[::2], group[1::2])
            ] + (group[-1:] if len(group) % 2 else [])
        stats.update(
            fixtures=1,
            pairs=len(pair_winners),
            wrap_pairs=wrap,
            wrong_pairs=wrong,
            unique_unbeaten=int(len(champions) == 1),
            ranking_correct=int(champions == [row["expected"]]),
            tournament_correct=int(group == [row["expected"]]),
        )
    return dict(
        modulus=modulus,
        scale=scale,
        nominal_step=1 / scale,
        nominal_half_range=modulus / (2 * scale),
        groups=counts,
    )


def main():
    fixtures = json.loads(Path("runs/stage_07/manifests/logits.json").read_text())
    profiles = [
        (131072, 256),
        (131072, 512),
        (131072, 1024),
        (262144, 1024),
        (262144, 2048),
    ]
    data = {
        "assumptions": "Exact rational input differences, nearest ties-even quantization, signed wrapping, lower ID on quantized zero. No encryption noise.",
        "profiles": [screen(fixtures, p, s) for p, s in profiles],
    }
    path = ROOT / "selector_comparison" / "quantization.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
