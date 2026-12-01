from fractions import Fraction

import pytest

from aevyx.crypto.integer_backend.arithmetic import Arithmetic
from aevyx.crypto.integer_backend.encrypted_model import forward_words, select_words
from aevyx.crypto.integer_backend.model import Interval, embeddings, forward
from aevyx.crypto.integer_selection import bits, decode
from experiments.crypto.integer_width_analysis import bounds


def simulated_gate(name, a, b):
    return {"AND": int.__and__, "OR": int.__or__, "XOR": int.__xor__}[name](a, b)


ARITHMETIC = Arithmetic(simulated_gate, lambda x: x ^ 1)


@pytest.mark.parametrize("a", range(-8, 8))
def test_signed_add_subtract_and_multiply(a):
    w = bits(a, 4)
    assert decode(ARITHMETIC.square(w), signed=True) == a * a
    for b in range(-8, 8):
        v = bits(b, 4)
        assert decode(ARITHMETIC.add(bits(a, 5), bits(b, 5)), signed=True) == a + b
        assert decode(ARITHMETIC.subtract(bits(a, 5), bits(b, 5)), signed=True) == a - b
        assert decode(ARITHMETIC.multiply(w, v), signed=True) == a * b
        assert decode(ARITHMETIC.constant(w, b, 8), signed=True) == a * b


@pytest.mark.parametrize("shift", (1, 2, 3, 4))
def test_signed_rounding(shift):
    for code in range(-32, 32):
        result = ARITHMETIC.rescale(bits(code, 6), shift)
        assert decode(result, signed=True) == round(Fraction(code, 1 << shift))


def test_affine_cancellation_and_bias():
    words = [bits(-3, 4), bits(5, 4), bits(-8, 4)]
    actual = ARITHMETIC.affine_lane(words, [7, -3, -4], -2, 10, 2)
    assert decode(actual, signed=True) == -3


def test_interval_widths_at_signed_limits():
    assert Interval(-8, 7).width == 4
    assert Interval(-8, 8).width == 5
    assert Interval(-8, 7).square() == Interval(0, 64)


def small_model():
    tensors = {
        "tokens": [[(t + i) % 7 - 3 for i in range(8)] for t in range(32)],
        "positions": [[(p - i) % 3 - 1 for i in range(8)] for p in range(16)],
    }
    for name, a, b in (
        ("q", 8, 8),
        ("k", 8, 8),
        ("v", 8, 8),
        ("o", 8, 8),
        ("up", 8, 16),
        ("down", 16, 8),
        ("head", 8, 32),
    ):
        tensors[name + "w"] = [
            [(i + 2 * j) % 5 - 2 for j in range(b)] for i in range(a)
        ]
        tensors[name + "b"] = [0] * b
    return dict(fractional=2, inverse_sqrt=1, tensors=tensors)


@pytest.mark.parametrize("length", (1, 2, 16))
def test_direct_word_pipeline(length):
    model = small_model()
    limits = bounds(model)[length]
    x = embeddings(model, list(range(length)))
    code = [[bits(v, limits["embedding"]["signed_width"]) for v in row] for row in x]
    logits = forward_words(model, code, limits, ARITHMETIC)
    expected = forward(model, x)
    assert [decode(word, signed=True) for word in logits] == expected
    _, token = select_words(logits, ARITHMETIC)
    assert decode(token) == max((*range(30), 31), key=lambda i: (expected[i], -i))


def test_original_token_selection_excludes_bos_and_allows_eos():
    logits = [bits(-3, 8) for _ in range(32)]
    logits[30] = bits(100, 8)
    logits[31] = bits(2, 8)
    _, token = select_words(logits, ARITHMETIC)
    assert decode(token) == 31


def test_signed_operations_with_opaque_bits():
    class CipherBit:
        def __init__(self, value):
            self.value = value

    def evaluate(name, a, b):
        return CipherBit(simulated_gate(name, a.value, b.value))

    arithmetic = Arithmetic(evaluate, lambda x: CipherBit(x.value ^ 1))
    left = [CipherBit(x) for x in bits(-21, 6)]
    right = [CipherBit(x) for x in bits(8, 6)]

    def read(word):
        return decode([v if type(v) is int else v.value for v in word], signed=True)

    assert read(arithmetic.multiply(left, right)) == -168
    assert read(arithmetic.square(left)) == 441
    assert read(arithmetic.rescale(arithmetic.multiply(left, right), 4)) == -10
    assert read(arithmetic.constant(left, -39, 12)) == 819
