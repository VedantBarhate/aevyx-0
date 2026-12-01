from fractions import Fraction

import pytest

from benchmarks.radix_transformer import counts
from experiments.crypto.stage75 import probe_inputs


@pytest.mark.parametrize("length", (1, 2, 4, 8, 12, 16))
def test_radix_workload_partition(length):
    result = counts(length)
    assert result["affine_lanes"] == 8 + 16 * length + 8 + 16 + 8 + 32
    assert result["encrypted_multiplies"] == 8 * length + 8 * length
    assert result["tournament_matches"] == 30


def test_probe_reference():
    tensors = {
        "tokens": [[42, -71, 5, 6, 543, -874, 4, -12345]],
        "positions": [[0] * 8],
    }
    for name in ("q", "k", "v"):
        tensors[name + "w"] = [[1234 * (i - j) for j in range(8)] for i in range(8)]
        tensors[name + "b"] = list(range(8))
    case = probe_inputs({"tensors": tensors, "inverse_sqrt": 23170}, {"context": [0]})
    query = [
        round(
            Fraction(
                sum(a * b for a, b in zip(case["embedding"], column, strict=True)),
                1 << 16,
            )
        )
        + bias
        for column, bias in zip(case["columns"], case["biases"], strict=True)
    ]
    assert query == case["expected_query"]
    dot = round(
        Fraction(sum(a * b for a, b in zip(query, case["key"], strict=True)), 1 << 16)
    )
    assert dot == case["expected_dot"]
    score = round(Fraction(dot * case["inverse_sqrt"], 1 << 16))
    assert round(Fraction(score * case["value"], 1 << 20)) == case["expected_weighted"]
