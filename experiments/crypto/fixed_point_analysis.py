"""Screen fixed-point fixtures and the frozen integer-arithmetic fallback."""

import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np

from aevyx.crypto.integer_selection import ELIGIBLE, quantize
from aevyx.crypto.weights import load_bundle

ROOT = Path("runs/stage_07_3/fixed_point")


def screen(fixtures, width, fractional):
    groups = defaultdict(
        lambda: dict(
            total=0,
            overflow=0,
            agrees=0,
            ties=0,
            max_error=0,
            error_sum=0,
            representation_count=0,
        )
    )
    scale = 1 << fractional
    for row in fixtures:
        group = groups[row["group"]]
        group["total"] += 1
        try:
            scores = [quantize(x, width, fractional) for x in row["logits"]]
        except OverflowError:
            group["overflow"] += 1
            continue
        winner = max(ELIGIBLE, key=lambda i: (scores[i], -i))
        group["agrees"] += int(winner == row["expected"])
        group["ties"] += int(sum(scores[i] == scores[winner] for i in ELIGIBLE) > 1)
        errors = [abs(code / scale - v) for code, v in zip(scores, row["logits"])]
        group["max_error"] = max(group["max_error"], max(errors))
        group["error_sum"] += sum(errors)
        group["representation_count"] += len(errors)
    for row in groups.values():
        count = row.pop("representation_count")
        total = row.pop("error_sum")
        row["mae"] = total / count if count else None
    limit = 1 << (width - 1)
    return dict(
        width=width,
        fractional=fractional,
        score_enclosure=(-14287 * scale >= -limit and 14570 * scale < limit),
        difference_enclosure=18735 * scale + 1 < limit,
        groups=groups,
    )


def integer_forward(client, w, rows, fractional):
    """Round every stated scale transition with ties-to-even and arbitrary-size ints."""
    scale = 1 << fractional
    peak = 0

    def encode(v):
        return np.vectorize(
            lambda x: round(Fraction(float(x)) * scale), otypes=[object]
        )(v)

    def rescale(value, divisor=scale):
        nonlocal peak
        data = np.asarray(value, dtype=object)
        peak = max(peak, max(abs(int(x)).bit_length() for x in data.flat))
        return np.vectorize(
            lambda x: round(Fraction(int(x), divisor)), otypes=[object]
        )(data)

    def affine(name, x):
        return rescale(x @ encode(w[name + "w"])) + encode(w[name + "b"])

    x = encode(client["tokens"][rows]) + encode(client["positions"][: len(rows)])
    q = affine("q", x[-1])
    k = affine("k", x)
    v = affine("v", x)
    inverse_sqrt = round(Fraction(1 / np.sqrt(8)) * scale)
    scores = rescale(rescale(k @ q) * inverse_sqrt)
    summary = rescale(scores @ v, 16 * scale)
    h = x[-1] + affine("o", summary)
    z = affine("up", h)
    result = affine("head", h + affine("down", z + rescale(z * z, 8 * scale)))
    return result, peak


def main():
    fixtures = json.loads(Path("runs/stage_07/manifests/logits.json").read_text())
    client, model = load_bundle("client"), load_bundle("original")
    fallback = []
    for frac in (8, 12, 16, 20):
        obs = []
        for row in fixtures:
            if row["group"] != "natural":
                continue
            scores, peak = integer_forward(client, model, row["context"], frac)
            winner = max(ELIGIBLE, key=lambda i: (scores[i], -i))
            obs.append(
                dict(
                    fixture=row["id"],
                    winner=winner,
                    reference=row["expected"],
                    max_error=max(
                        abs(float(q) / (1 << frac) - v)
                        for q, v in zip(scores, row["logits"])
                    ),
                    accumulator_bits=peak,
                )
            )
        fallback.append(
            dict(
                fractional=frac,
                rows=obs,
                agreement=sum(x["winner"] == x["reference"] for x in obs),
                max_error=max(x["max_error"] for x in obs),
                peak_accumulator_bits=max(x["accumulator_bits"] for x in obs),
            )
        )
    ROOT.mkdir(parents=True, exist_ok=True)
    report = dict(
        formats=[
            screen(fixtures, w, f)
            for w in (16, 24, 32, 40, 48)
            for f in (8, 12, 16, 20)
        ],
        fallback=fallback,
    )
    (ROOT / "analysis.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(
        [
            (
                x["fractional"],
                x["agreement"],
                x["max_error"],
                x["peak_accumulator_bits"],
            )
            for x in fallback
        ]
    )


if __name__ == "__main__":
    main()
