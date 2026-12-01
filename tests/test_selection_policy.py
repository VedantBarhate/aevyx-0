"""Plaintext acceptance checks that run without the optional OpenFHE binding."""

import pytest

from experiments.crypto.model_logit_fixtures import eligible_order, row


def test_bos_exclusion_and_eos_eligibility():
    logits = [-20.0] * 32
    logits[30] = 120.0
    logits[31] = -2.0
    assert eligible_order(logits)[0] == 31
    assert 30 not in eligible_order(logits)
    assert row("stress", "bos", logits)["margin"] == 18.0


def test_reference_tie_prefers_lowest_eligible_id():
    assert eligible_order([0.0] * 32) == [*range(30), 31]


@pytest.mark.parametrize(
    "logits", [[0] * 31, [0] * 31 + [float("nan")], [float("inf")] * 32]
)
def test_fixture_reference_rejects_invalid_logits(logits):
    with pytest.raises(ValueError, match="32 finite"):
        eligible_order(logits)
