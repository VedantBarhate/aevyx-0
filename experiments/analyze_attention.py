"""Summarize final-query scores and signed value contributions by lag."""
from typing import Any

import torch
from torch import Tensor

from aevyx.diagnostics import distribution


def attention_summary(tensors: dict[str, Tensor], polynomial: bool) -> dict[str, Any]:
    """Use the sampled final query and report per-key contribution norms."""
    scores = tensors["attention_scores"][:, -1]
    weights = tensors["attention_weights"][:, -1]
    contributions = weights[..., None] * tensors["value"]
    result = dict(
        example_raw=scores[0].tolist(),
        example_masked=tensors["masked_attention_scores"][0, -1].tolist(),
        first_query_raw=tensors["attention_scores"][0, 0].tolist(),
        first_query_masked=tensors["masked_attention_scores"][0, 0].tolist(),
        example_aggregation=tensors["attention_aggregation"][0, -1].tolist(),
        signed_distribution=distribution(scores),
        positive_scores=distribution(scores[scores > 0]),
        negative_scores=distribution(scores[scores < 0]),
        positive_fraction=float((scores > 0).float().mean()),
        negative_fraction=float((scores < 0).float().mean()),
        by_lag=[dict(lag=i, mean_abs_score=float(scores[:, -i-1].abs().mean()),
                     mean_contribution_l2=float(contributions[:, -i-1].norm(dim=-1).mean()))
                for i in range(scores.shape[1])],
    )
    if not polynomial:
        result["mean_softmax_entropy_nats"] = float(-torch.special.xlogy(weights, weights).sum(-1).mean())
    return result
