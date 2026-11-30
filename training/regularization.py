"""Optional training-only penalties for large intermediate activations."""
from collections.abc import Mapping

from torch import Tensor

TENSORS = frozenset({
    "feed_forward_pre_activation", "polynomial_activation", "feed_forward_residual", "logits",
})


def range_penalty(tensors: Mapping[str, Tensor], thresholds: Mapping[str, float]) -> Tensor:
    """Average squared relative excess across monitored tensors."""
    return sum(
        ((tensors[name].abs() / level - 1).relu().square().mean())
        for name, level in thresholds.items()
    ) / len(thresholds)
