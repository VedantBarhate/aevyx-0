"""Evaluate identical final window targets at several context lengths."""
from collections.abc import Iterable
from time import perf_counter
from typing import Any

import torch
from torch import Tensor

from aevyx.model import AevyxModel
from training.metrics import TokenMetrics, cross_entropy


@torch.inference_mode()
def evaluate_context(model: AevyxModel, batches: Iterable[tuple[Tensor, Tensor]],
                     contexts: list[int]) -> dict[str, Any]:
    """Use the last target of each window and reset positions for each suffix."""
    if not contexts or any(not 1 <= length <= model.context_length for length in contexts):
        raise ValueError("Context lengths must fit the trained context")
    model.eval()
    metrics = {length: TokenMetrics() for length in contexts}
    timing = dict.fromkeys(contexts, 0.0)
    for inputs, targets in batches:
        target = targets[:, -1]
        for length in contexts:
            start = perf_counter()
            logits = model.forward_last_embeddings(model.embed(inputs[:, -length:]))
            timing[length] += perf_counter() - start
            metrics[length].update(float(cross_entropy(logits, target)), logits, target)
    return {str(n): {**m.result(), "inference_seconds": timing[n],
                     "microseconds_per_target": 1e6 * timing[n] / m.tokens}
            for n, m in metrics.items()}
