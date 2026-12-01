"""Lower the fixed-point schedule to signed Boolean words."""

from aevyx.crypto.integer_selection import ELIGIBLE, bits, tournament


def forward_words(model, x, limits, arithmetic, phase=lambda name: None):
    if not 1 <= len(x) <= 16 or any(len(row) != 8 for row in x):
        raise ValueError("Expected 1 to 16 embedding rows of dimension 8")
    fraction = model["fractional"]
    weights = model["tensors"]

    def width(name):
        return limits[name]["signed_width"]

    def fit(word, size):
        return arithmetic.extend(word, size) if len(word) < size else word[:size]

    def affine(name, row):
        return [
            fit(
                arithmetic.affine_lane(
                    row, column, bias, width(name + "_raw"), fraction
                ),
                width(name),
            )
            for column, bias in zip(
                zip(*weights[name + "w"], strict=True), weights[name + "b"], strict=True
            )
        ]

    def residual(name, a, b):
        size = width(name)
        return [
            arithmetic.add(fit(i, size), fit(j, size))
            for i, j in zip(a, b, strict=True)
        ]

    def dot(name, first, second, shift):
        size = width(name + "_raw")
        result = [0] * size
        for left, right in zip(first, second, strict=True):
            result = arithmetic.add(result, fit(arithmetic.multiply(left, right), size))
        return fit(arithmetic.rescale(result, shift), width(name))

    phase("qkv")
    q = affine("q", x[-1])
    keys = [affine("k", row) for row in x]
    values = [affine("v", row) for row in x]
    phase("attention")
    scores = []
    for key in keys:
        qk = dot("qk", key, q, fraction)
        raw = arithmetic.constant(qk, model["inverse_sqrt"], width("score_raw"))
        scores.append(fit(arithmetic.rescale(raw, fraction), width("score")))
    summary = [
        dot("summary", scores, column, fraction + 4)
        for column in zip(*values, strict=True)
    ]
    h = residual("attention_residual", x[-1], affine("o", summary))
    phase("feed_forward")
    z = affine("up", h)
    activated = []
    for value in z:
        square = fit(arithmetic.square(value), width("square_raw"))
        extra = arithmetic.rescale(square, fraction + 3)
        size = width("activation")
        activated.append(arithmetic.add(fit(value, size), fit(extra, size)))
    h = residual("ff_residual", h, affine("down", activated))
    phase("head")
    return affine("head", h)


def select_words(logits, arithmetic):
    """Use the established tournament at the proven signed logit width."""
    if len(logits) != 32:
        raise ValueError("Expected the full vocabulary")
    candidates = [(logits[token], bits(token, 5)) for token in ELIGIBLE]
    return tournament(candidates, arithmetic.gate, arithmetic.invert, 0)
