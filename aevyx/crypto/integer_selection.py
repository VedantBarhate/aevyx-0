"""Fixed-point encoding and an exact Boolean selection circuit."""

from fractions import Fraction

ELIGIBLE = (*range(30), 31)


def quantize(value, width, fractional):
    code = round(Fraction(value) * (1 << fractional))
    if not -(1 << (width - 1)) <= code < (1 << (width - 1)):
        raise OverflowError(f"Score exceeds signed {width}-bit format")
    return code


def bits(value, width):
    return [(value >> i) & 1 for i in range(width)]


def decode(values, *, signed=False):
    total = sum(int(x) << i for i, x in enumerate(values))
    return total - (1 << len(values)) if signed and values[-1] else total


def select_bit(gate, control, left, right):
    return gate("XOR", left, gate("AND", control, gate("XOR", left, right)))


def right_larger(gate, negate, left, right, zero):
    """Scan low bits first so the highest difference overrides the carry."""
    if not left or len(left) != len(right):
        raise ValueError("Expected equal nonempty score widths")
    choice = zero
    for i, (a, b) in enumerate(zip(left, right)):
        if i == len(left) - 1:
            a, b = negate(a), negate(b)
        choice = select_bit(gate, gate("XOR", a, b), choice, b)
    return choice


def tournament(candidates, gate, negate, zero):
    """Advance adjacent ciphertext records. Lower public IDs start on the left."""
    if not candidates:
        raise ValueError("Expected at least one candidate")
    while len(candidates) > 1:
        winners = []
        for (left_score, left_id), (right_score, right_id) in zip(
            candidates[::2], candidates[1::2]
        ):
            choice = right_larger(gate, negate, left_score, right_score, zero)
            winners.append(
                (
                    [
                        select_bit(gate, choice, a, b)
                        for a, b in zip(left_score, right_score)
                    ],
                    [select_bit(gate, choice, a, b) for a, b in zip(left_id, right_id)],
                )
            )
        candidates = winners + (candidates[-1:] if len(candidates) % 2 else [])
    return candidates[0]


def add_words(gate, left, right, zero, *, carry=None):
    """Fixed-width Boolean addition with an optional encrypted carry."""
    if len(left) != len(right):
        raise ValueError("Expected equal addend widths")
    carry = zero if carry is None else carry
    out = []
    for a, b in zip(left, right):
        different = gate("XOR", a, b)
        out.append(gate("XOR", different, carry))
        carry = select_bit(gate, different, a, carry)
    return out


def multiply_unsigned(gate, left, right, zero):
    width = len(left) + len(right)
    out = [zero] * width
    for i, bit in enumerate(right):
        row = [zero] * i + [gate("AND", a, bit) for a in left]
        out = add_words(gate, out, row + [zero] * (width - len(row)), zero)
    return out


def round_unsigned(gate, product, fractional, zero):
    """Shift and round to nearest, with ties going to the even integer."""
    quotient = product[fractional:]
    lower = quotient[0]
    for bit in product[: fractional - 1]:
        lower = gate("OR", lower, bit)
    up = gate("AND", product[fractional - 1], lower)
    return add_words(gate, quotient, [zero] * len(quotient), zero, carry=up)
