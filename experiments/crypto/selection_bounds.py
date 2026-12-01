"""Conservative exact-rational bounds for the frozen Float64 decoder."""

import json
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from aevyx.crypto.weights import load_bundle

ROOT = Path("runs/stage_07_1")
SQRT8 = (F("2.8284271247461900"), F("2.8284271247461902"))
ZERO = (F(0), F(0))


def plus(a, b):
    return a[0] + b[0], a[1] + b[1]


def times(a, b):
    products = [x * y for x in a for y in b]
    return min(products), max(products)


def affine(x, weights, bias):
    return [
        sum_intervals(
            (times(value, (F(float(w)), F(float(w)))) for value, w in zip(x, column)),
            (F(float(b)), F(float(b))),
        )
        for column, b in zip(weights.T, bias)
    ]


def sum_intervals(values, initial=ZERO):
    for value in values:
        initial = plus(initial, value)
    return initial


def activation(interval):
    lower, upper = interval
    points = [lower, upper]
    if lower <= -4 <= upper:
        points.append(F(-4))
    values = [x + x * x / 8 for x in points]
    return min(values), max(values)


def bounds(client, model):
    assert SQRT8[0] ** 2 < 8 < SQRT8[1] ** 2
    tokens = client["tokens"]
    # Allow every vocabulary ID at every position, including BOS and EOS.
    x = [
        [
            (
                min(F(float(row[j])) for row in tokens) + F(float(p)),
                max(F(float(row[j])) for row in tokens) + F(float(p)),
            )
            for j, p in enumerate(position)
        ]
        for position in client["positions"]
    ]

    def layer(name, value):
        return affine(value, model[name + "w"], model[name + "b"])

    keys = [layer("k", row) for row in x]
    values = [layer("v", row) for row in x]
    head = [[F(float(v)) for v in row] for row in model["headw"]]
    bias = [F(float(v)) for v in model["headb"]]
    rows = []
    for length in range(1, 17):
        query = layer("q", x[length - 1])
        scores = [
            times(
                sum_intervals(times(q, k) for q, k in zip(query, key)),
                (1 / SQRT8[1], 1 / SQRT8[0]),
            )
            for key in keys[:length]
        ]
        attention = [
            times(
                sum_intervals(
                    times(score, value[j]) for score, value in zip(scores, values)
                ),
                (F(1, 16), F(1, 16)),
            )
            for j in range(8)
        ]
        h = [plus(a, b) for a, b in zip(x[length - 1], layer("o", attention))]
        transformed = layer("down", [activation(i) for i in layer("up", h)])
        h = [plus(a, b) for a, b in zip(h, transformed)]
        logits = layer("head", h)
        differences = [
            sum_intervals(
                (times(value, (w[i] - w[j], w[i] - w[j])) for value, w in zip(h, head)),
                (bias[i] - bias[j], bias[i] - bias[j]),
            )
            for i, j in combinations([*range(30), 31], 2)
        ]
        # Round display quantities outwards to integral units.
        lo = min(a for a, _ in logits)
        hi = max(b for _, b in logits)
        gap = max(max(abs(a), abs(b)) for a, b in differences)
        rows.append(
            dict(
                context=length,
                lower=lo.__floor__(),
                upper=hi.__ceil__(),
                eligible_difference=gap.__ceil__(),
            )
        )
    return rows


def conditioned_full_window(client, model, *, partitions=1):
    """Condition on the actual final token and combine each prior row's 32 legal choices."""

    def weights(name):
        return [[F(float(w)) for w in column] for column in model[name + "w"].T]

    def dot(x, y):
        return sum(a * b for a, b in zip(x, y))

    def project(x, columns, biases):
        return [dot(x, col) + b for col, b in zip(columns, biases)]

    def bias(name):
        return [F(float(b)) for b in model[name + "b"]]

    embeddings = [
        [
            [F(float(t)) + F(float(p)) for t, p in zip(token, pos)]
            for token in client["tokens"]
        ]
        for pos in client["positions"]
    ]
    kw, vw, ow, qw = [weights(name) for name in ("k", "v", "o", "q")]
    kb, vb, ob, qb = [bias(name) for name in ("k", "v", "o", "q")]
    k = [[project(x, kw, kb) for x in row] for row in embeddings]
    vo = [
        [project(project(x, vw, vb), ow, [F(0)] * 8) for x in row] for row in embeddings
    ]
    divisor = (1 / (16 * SQRT8[1]), 1 / (16 * SQRT8[0]))
    lo, hi, gap = None, None, F(0)
    heads, hb = weights("head"), bias("head")
    for index, x in enumerate(embeddings[-1]):
        q = project(x, qw, qb)
        acc = [ZERO] * 8
        for position, keys in enumerate(k):
            choices = [index] if position == 15 else range(len(keys))
            contributions = [
                [d * v for v in vo[position][i]]
                for i in choices
                for d in [dot(q, keys[i])]
            ]
            acc = [
                plus(a, (min(col), max(col)))
                for a, col in zip(acc, zip(*contributions))
            ]
        h = [plus(times(a, divisor), (u + b, u + b)) for a, u, b in zip(acc, x, ob)]
        axis = max(range(len(h)), key=lambda i: h[i][1] - h[i][0])
        start, stop = h[axis]
        step = (stop - start) / partitions
        for segment in range(partitions):
            subset = h.copy()
            subset[axis] = (start + segment * step, start + (segment + 1) * step)
            z = affine(subset, model["upw"], model["upb"])
            res = affine([activation(a) for a in z], model["downw"], model["downb"])
            output = [plus(a, b) for a, b in zip(subset, res)]
            logits = affine(output, model["headw"], model["headb"])
            lower, upper = min(a for a, _ in logits), max(b for _, b in logits)
            lo = lower if lo is None else min(lo, lower)
            hi = upper if hi is None else max(hi, upper)
            for a, b in combinations([*range(30), 31], 2):
                interval = sum_intervals(
                    (
                        times(x, (u - v, u - v))
                        for x, u, v in zip(output, heads[a], heads[b])
                    ),
                    (hb[a] - hb[b], hb[a] - hb[b]),
                )
                gap = max(gap, abs(interval[0]), abs(interval[1]))
    return dict(
        lower=lo.__floor__(), upper=hi.__ceil__(), eligible_difference=gap.__ceil__()
    )


def main():
    model, client = load_bundle("original"), load_bundle("client")
    rows = bounds(client, model)
    conditioned = conditioned_full_window(client, model)
    original = json.loads(Path("runs/stage_07/manifests/logits.json").read_text())
    natural = [r["logits"] for r in original if r["group"] == "natural"]
    assert all(
        rows[len(r["context"]) - 1]["lower"]
        <= min(r["logits"])
        <= max(r["logits"])
        <= rows[len(r["context"]) - 1]["upper"]
        for r in original
        if r["group"] == "natural"
    )
    out = dict(
        contexts=rows,
        conditioned_full_window=conditioned,
        natural_interval=[min(map(min, natural)), max(map(max, natural))],
        natural_max_interval_width=max(max(x) - min(x) for x in natural),
        natural_cases=len(natural),
        exact_weight_arithmetic="binary Float64 weights represented as rationals",
    )
    path = ROOT / "numerical_bounds" / "intervals.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
