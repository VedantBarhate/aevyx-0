"""Native ciphertext metadata and trusted-side approximation statistics."""
from typing import Any

import numpy as np


def cipher_metadata(vector: Any, context: Any = None) -> dict[str, float | int]:
    """Read actual SEAL ciphertext state for one packed ciphertext."""
    native, = vector.ciphertext()
    info = dict(moduli=native.coeff_modulus_size(), components=native.size(), scale=native.scale)
    if context is not None:
        node = context.seal_context().data.get_context_data(native.parms_id())
        info["chain_index"] = node.chain_index()
    return info


def errors(actual: np.ndarray, expected: np.ndarray) -> dict[str, Any]:
    """Summarize error with a 1e-6 relative denominator floor."""
    actual, expected = np.asarray(actual), np.asarray(expected)
    if actual.shape != expected.shape or not expected.size or not np.isfinite(expected).all():
        raise ValueError("Reference and result must have matching nonempty shapes and a finite reference")
    mask = np.isfinite(actual)
    values = np.abs(actual[mask] - expected[mask])
    result = dict(count=int(actual.size), nonfinite=int((~mask).sum()))
    if values.size:
        result.update(mean=float(values.mean()), max=float(values.max()), median=float(np.median(values)),
                      rmse=float(np.sqrt(np.mean(values**2))),
                      p95=float(np.percentile(values, 95)) if values.size >= 20 else None,
                      p99=float(np.percentile(values, 99)) if values.size >= 100 else None,
                      mean_relative=float(np.mean(values / np.maximum(abs(expected[mask]), 1e-6))))
    return result
