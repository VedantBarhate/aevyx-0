"""Polynomial activation used by the decoder."""
from torch import Tensor


def polynomial_activation(x: Tensor, coefficient: float = 0.125) -> Tensor:
    """Evaluate the quadratic activation with explicit multiplication."""
    return x + coefficient * (x * x)
