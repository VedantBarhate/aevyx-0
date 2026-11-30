"""Single-head causal attention with public, fixed scaling."""
from collections.abc import Callable
from math import sqrt

import torch
from torch import Tensor, nn

Observer = Callable[[str, Tensor], None]


class CausalAttention(nn.Module):
    """Project queries, keys and values and aggregate without normalization."""

    def __init__(self, width: int, context: int) -> None:
        super().__init__()
        self.width = width
        self.context = context
        self.score_scale = 1 / sqrt(width)
        self.value_scale = 1 / context
        self.use_softmax = False
        self.query = nn.Linear(width, width)
        self.key = nn.Linear(width, width)
        self.value = nn.Linear(width, width)
        self.output = nn.Linear(width, width)
        self.register_buffer("mask", torch.ones(context, context).tril(), persistent=False)

    def forward(self, x: Tensor, *, last: bool = False, observe: Observer | None = None) -> Tensor:
        """Compute all causal positions or only the final query position."""
        if x.ndim != 3 or x.shape[0] == 0 or x.shape[-1] != self.width:
            raise ValueError(f"Expected embeddings shaped [batch, sequence, {self.width}] with a nonempty batch")
        length = x.shape[1]
        if not 1 <= length <= self.context:
            raise ValueError(f"Sequence length must be between 1 and {self.context}")
        q = self.query(x[:, -1:] if last else x)
        k, v = self.key(x), self.value(x)
        scores = (q @ k.transpose(-2, -1)) * self.score_scale
        mask = self.mask[length - 1:length, :length] if last else self.mask[:length, :length]
        masked = scores * mask
        if self.use_softmax:
            weights = scores.masked_fill(mask == 0, -torch.inf).softmax(dim=-1)
            aggregated = weights @ v
        else:
            weights = masked * self.value_scale if observe is not None else None
            aggregated = (masked @ v) * self.value_scale
        output = self.output(aggregated)
        if observe is not None:
            for name, tensor in (
                ("query", q), ("key", k), ("value", v), ("attention_scores", scores),
                ("masked_attention_scores", masked), ("attention_aggregation", aggregated),
                ("attention_projection", output),
            ):
                observe(name, tensor)
            observe("attention_weights", weights)
        return output
