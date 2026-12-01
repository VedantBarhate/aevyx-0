"""Verify the signed circuit as an exact plaintext gate model."""

from operator import and_, or_, xor

import pytest

from aevyx.crypto.integer_selection import (
    ELIGIBLE,
    bits,
    decode,
    quantize,
    right_larger,
    tournament,
)


def gate(name, a, b):
    return {"XOR": xor, "AND": and_, "OR": or_}[name](a, b)


def negate(x):
    return 1 - x


def test_signed_comparison_exhaustive():
    for a in range(-8, 8):
        for b in range(-8, 8):
            assert right_larger(gate, negate, bits(a, 4), bits(b, 4), 0) == (b > a)


def test_fixed_point_ties_overflow_and_signed_roundtrip():
    assert quantize(0.5, 4, 0) == 0
    assert quantize(-1.5, 4, 0) == -2
    assert decode(bits(-8, 4), signed=True) == -8
    with pytest.raises(OverflowError):
        quantize(8, 4, 0)


def test_full_odd_tournament_keeps_original_ids_and_excludes_bos():
    for values, expected in (
        ({30: 100, 29: 5, 31: 6}, 31),
        ({30: 100, 12: 5, 31: 5}, 12),
    ):
        rows = [(bits(values.get(i, -1), 8), bits(i, 5)) for i in ELIGIBLE]
        _, winner = tournament(rows, gate, negate, 0)
        assert decode(winner) == expected


def test_boolean_product_rescale_uses_nearest_even():
    from aevyx.crypto.integer_selection import (
        add_words,
        multiply_unsigned,
        round_unsigned,
    )

    assert decode(add_words(gate, bits(-17, 6), bits(21, 6), 0), signed=True) == 4
    for a, b, result in [(21, 8, 10), (23, 8, 12), (21, 9, 12)]:
        word = multiply_unsigned(gate, bits(a, 6), bits(b, 6), 0)
        assert decode(round_unsigned(gate, word, 4, 0)) == result


def test_public_integer_archive_rejects_extra_key_and_missing_input(tmp_path):
    from experiments.crypto.public_integer_selection import filenames, validate_archive

    for name in filenames() | {"context.bin", "boot.bin", "zero.bin"}:
        (tmp_path / name).touch()
    validate_archive(tmp_path)
    (tmp_path / "secret.bin").touch()
    with pytest.raises(ValueError, match="Unexpected public"):
        validate_archive(tmp_path)
    with pytest.raises(ValueError, match="Unexpected public"):
        validate_archive(tmp_path.parent)
