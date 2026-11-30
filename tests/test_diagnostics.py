import pytest
import torch

from aevyx.diagnostics import distribution, margin_analysis


def test_distribution():
    result = distribution(torch.tensor([-4., 2., 0., float("nan"), float("inf")]), [2])
    assert result["nonfinite"] == 2
    assert (result["min"], result["max"], result["max_abs"]) == (-4, 2, 4)
    assert result["percentiles"]["50"] == 2
    assert result["rms"] == pytest.approx((20/3)**.5)
    assert result["exceed"]["2"] == pytest.approx(1/3)


def test_margin_and_simulated_agreement():
    logits = torch.zeros(2, 32)
    logits[:, 30] = 100
    logits[0, 31] = 3.
    result = margin_analysis(logits, [.01], 42)
    assert result["min"] == 0 and result["percentiles"]["50"] == 1.5
    assert result["near_tied"] == .5
    assert result["guaranteed_fraction"]["0.01"] == .5
    assert result == margin_analysis(logits, [.01], 42)
    assert result == margin_analysis(logits.requires_grad_(), iter([.01]), 42)
    with pytest.raises(ValueError, match="Perturbation scales"):
        margin_analysis(logits, [-.01], 42)
