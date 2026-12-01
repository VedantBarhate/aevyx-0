"""Fast safety and numerical checks for the Stage 7.1 recovery harness."""

from fractions import Fraction as F

import pytest

from experiments.crypto.openfhe_recovery import public_inventory
from experiments.crypto.recovery_selection_analysis import screen
from experiments.crypto.selection_bounds import activation, times


def test_interval_quadratic_includes_nonmonotonic_minimum():
    assert activation((F(-7), F(-1))) == (F(-2), F(-7, 8))
    assert times((F(-3), F(2)), (F(-4), F(5))) == (F(-15), F(12))


def test_public_allowlist_excludes_secret_artifacts(tmp_path):
    for name in (
        "context",
        "public",
        "binfhe",
        "reverse",
        "left",
        "right",
        "multiply",
        "rotate",
        "boot-262144",
        "phase",
    ):
        (tmp_path / name).touch()
    assert public_inventory(tmp_path) == ["boot-262144"]
    (tmp_path / "secret").touch()
    with pytest.raises(ValueError, match="Unexpected public"):
        public_inventory(tmp_path)


def test_nominal_quantization_exposes_wrap_and_respects_bos_exclusion():
    logits = [0.0] * 32
    logits[30] = 120.0
    logits[31] = 78.0
    fixtures = [dict(group="stress", logits=logits, expected=31)]
    wide = screen(fixtures, 131072, 512)["groups"]["stress"]
    narrow = screen(fixtures, 131072, 1024)["groups"]["stress"]
    assert wide["ranking_correct"] == 1 and wide["wrap_pairs"] == 0
    assert narrow["ranking_correct"] == 0 and narrow["wrap_pairs"] == 30
