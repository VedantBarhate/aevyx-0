"""Validated single-vector operations backed by TenSEAL CKKS."""
from typing import Any

import numpy as np


def apply(name: str, x: Any, other: Any = None) -> Any:
    """Run one encrypted operation without decryption."""
    length = x.size()
    if name in {"add", "subtract", "multiply", "dot"}:
        if other is None or other.size() != length:
            raise ValueError("Encrypted operands must have identical logical lengths")
        if name == "add":
            return x + other
        if name == "subtract":
            return x - other
        if name == "multiply":
            return x * other
        return x.dot(other)
    if name == "square":
        return x.square()
    if name == "sum":
        return x.sum()
    if name == "polynomial":
        return x + x.square() * .125
    if name == "factored":
        return x * (x * .125 + 1.)
    if name == "roundtrip":
        return x
    if name not in {"matrix", "affine", "add_plain", "mul_plain", "dot_plain"}:
        raise ValueError(f"Unsupported encrypted operation {name!r}")
    if name in {"matrix", "affine"}:
        weight, bias = (other, None) if name == "matrix" else other
        weight = np.asarray(weight, dtype=np.float64)
        if (weight.ndim != 2 or weight.shape[0] != length or
                not 1 <= weight.shape[1] <= 4096 or not np.isfinite(weight).all()):
            raise ValueError("Matrix must have input-by-output shape and finite coefficients")
        if bias is not None:
            bias = np.asarray(bias, dtype=np.float64)
            if bias.shape != (weight.shape[1],) or not np.isfinite(bias).all():
                raise ValueError("Bias must match the output dimension")
        projected = x.mm(weight.tolist())
        return projected if bias is None else projected + bias.tolist()
    plain = np.asarray(other, dtype=np.float64)
    if not np.isfinite(plain).all() or (plain.shape != (length,) and
                                       (plain.ndim != 0 or name == "dot_plain")):
        raise ValueError("Plain operand must be finite and match ciphertext length")
    if name == "add_plain":
        return x + plain.tolist()
    if name == "mul_plain":
        return x * plain.tolist()
    return x.dot(plain.tolist())
