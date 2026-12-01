"""Independent integer transformer and conservative interval evaluation."""

from dataclasses import dataclass
from fractions import Fraction


def rounded(value, divisor):
    if type(value) is Interval:
        return Interval(rounded(value.low, divisor), rounded(value.high, divisor))
    return round(Fraction(value, divisor))


@dataclass(frozen=True)
class Interval:
    low: int
    high: int

    def __add__(self, other):
        if type(other) is int:
            other = Interval(other, other)
        return Interval(self.low + other.low, self.high + other.high)

    __radd__ = __add__

    def __mul__(self, other):
        if type(other) is int:
            other = Interval(other, other)
        products = (
            self.low * other.low,
            self.low * other.high,
            self.high * other.low,
            self.high * other.high,
        )
        return Interval(min(products), max(products))

    def square(self):
        lower = 0 if self.low <= 0 <= self.high else min(self.low**2, self.high**2)
        return Interval(lower, max(self.low**2, self.high**2))

    @property
    def width(self):
        return 1 + max(
            max(0, self.high).bit_length(), max(0, -self.low - 1).bit_length()
        )


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def embeddings(model, tokens):
    if not 1 <= len(tokens) <= 16 or any(not 0 <= x < 32 for x in tokens):
        raise ValueError("Expected 1 to 16 vocabulary IDs")
    return [
        [
            x + y
            for x, y in zip(
                model["tensors"]["tokens"][token],
                model["tensors"]["positions"][i],
                strict=True,
            )
        ]
        for i, token in enumerate(tokens)
    ]


def embedding_bounds(model, length):
    weights = model["tensors"]
    columns = list(zip(*weights["tokens"], strict=True))
    return [
        [
            Interval(min(col) + pos, max(col) + pos)
            for col, pos in zip(columns, row, strict=True)
        ]
        for row in weights["positions"][:length]
    ]


def forward(model, x, observe=lambda name, value: value):
    scale = 1 << model["fractional"]
    weights = model["tensors"]

    def affine(name, row):
        return [
            observe(
                name, rounded(observe(name + "_raw", dot(row, column)), scale) + bias
            )
            for column, bias in zip(
                zip(*weights[name + "w"], strict=True), weights[name + "b"], strict=True
            )
        ]

    def residual(name, a, b):
        return [observe(name, i + j) for i, j in zip(a, b, strict=True)]

    q = affine("q", x[-1])
    keys = [affine("k", row) for row in x]
    values = [affine("v", row) for row in x]
    scores = []
    for key in keys:
        dot_code = observe("qk", rounded(observe("qk_raw", dot(key, q)), scale))
        scaled = observe("score_raw", dot_code * model["inverse_sqrt"])
        scores.append(observe("score", rounded(scaled, scale)))
    summary = [
        observe(
            "summary", rounded(observe("summary_raw", dot(scores, column)), 16 * scale)
        )
        for column in zip(*values, strict=True)
    ]
    h = residual("attention_residual", x[-1], affine("o", summary))
    z = affine("up", h)
    active = []
    for value in z:
        square = value.square() if type(value) is Interval else value**2
        extra = rounded(observe("square_raw", square), 8 * scale)
        active.append(observe("activation", value + extra))
    return affine("head", residual("ff_residual", h, affine("down", active)))
