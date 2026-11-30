"""Aevyx-0 decoder and its embedding-level inference interface."""
from typing import Any

import torch
from torch import Tensor, nn
from torch.nn.functional import gelu

from aevyx.activations import polynomial_activation
from aevyx.attention import CausalAttention, Observer
from aevyx.config import load_config


class TransformerBlock(nn.Module):
    """One causal attention layer and one quadratic feed-forward layer."""

    def __init__(self, width: int, hidden: int, context: int, coefficient: float) -> None:
        super().__init__()
        self.attention = CausalAttention(width, context)
        self.expand = nn.Linear(width, hidden)
        self.contract = nn.Linear(hidden, width)
        self.coefficient = coefficient
        self.norm1 = None
        self.norm2 = None
        self.use_gelu = False

    def forward(self, x: Tensor, *, last: bool = False, observe: Observer | None = None) -> Tensor:
        """Apply attention and feed-forward residuals at the requested positions."""
        attention = self.attention(self.norm1(x) if self.norm1 is not None else x,
                                   last=last, observe=observe)
        h = (x[:, -1:] if last else x) + attention
        pre = self.expand(self.norm2(h) if self.norm2 is not None else h)
        activated = gelu(pre) if self.use_gelu else polynomial_activation(pre, self.coefficient)
        y = h + self.contract(activated)
        if observe is not None:
            observe("attention_residual", h)
            observe("feed_forward_pre_activation", pre)
            observe("gelu_activation" if self.use_gelu else "polynomial_activation", activated)
            observe("feed_forward_residual", y)
        return y


class AevyxModel(nn.Module):
    """Learned embeddings, a single decoder block and an untied logit head."""

    def __init__(self, architecture: dict[str, Any] | None = None, *, seed: int | None = None) -> None:
        super().__init__()
        defaults = load_config()
        architecture = defaults["model"] | (architecture or {})
        supported = dict(
            transformer_blocks=1, attention_heads=1, positional_embeddings="learned",
            layer_norm=False, residual_connections=True, linear_biases=True,
            weight_tying=False, dropout=0,
        )
        if any(architecture[key] != value for key, value in supported.items()):
            raise ValueError("Aevyx-0 requires one block, one head, learned positions, biases and residuals")
        self.architecture = architecture
        self.context_length = architecture["context_length"]
        self.vocab_size = architecture["vocab_size"]
        width = architecture["embedding_dim"]
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(
                defaults["reproducibility"]["seed"] if seed is None else seed
            )
            self.token_embeddings = nn.Embedding(self.vocab_size, width)
            self.position_embeddings = nn.Embedding(self.context_length, width)
            self.block = TransformerBlock(
                width, architecture["feed_forward_dim"], self.context_length,
                architecture["activation_coefficient"],
            )
            self.head = nn.Linear(width, self.vocab_size)
            for layer in self.modules():
                if isinstance(layer, nn.Linear):
                    nn.init.xavier_uniform_(layer.weight, gain=architecture["linear_gain"])
                    nn.init.zeros_(layer.bias)
                elif isinstance(layer, nn.Embedding):
                    nn.init.normal_(layer.weight, std=architecture["embedding_std"])

    def embed(self, token_ids: Tensor, *, observe: Observer | None = None) -> Tensor:
        """Look up token and window-relative positional embeddings."""
        if token_ids.ndim != 2 or token_ids.shape[0] == 0:
            raise ValueError("Expected token IDs shaped [batch, sequence] with a nonempty batch")
        if token_ids.dtype not in (torch.int32, torch.int64):
            raise ValueError("Token IDs must be int32 or int64")
        length = token_ids.shape[1]
        if not 1 <= length <= self.context_length:
            raise ValueError(f"Sequence length must be between 1 and {self.context_length}")
        tokens = self.token_embeddings(token_ids)
        positions = self.position_embeddings(torch.arange(length, device=token_ids.device))
        embeddings = tokens + positions
        if observe is not None:
            observe("token_embeddings", tokens)
            observe("positional_embeddings", positions)
            observe("combined_embeddings", embeddings)
        return embeddings

    def forward_embeddings(self, embeddings: Tensor, *, observe: Observer | None = None) -> Tensor:
        """Return all logits from supplied token-plus-position embeddings."""
        logits = self.head(self.block(embeddings, observe=observe))
        if observe is not None:
            observe("logits", logits)
        return logits

    def forward_last_embeddings(self, embeddings: Tensor, *, observe: Observer | None = None) -> Tensor:
        """Return final-position logits using one query in the single block."""
        logits = self.head(self.block(embeddings, last=True, observe=observe)[:, 0])
        if observe is not None:
            observe("logits", logits)
        return logits


    def forward(self, token_ids: Tensor, *, observe: Observer | None = None) -> Tensor:
        """Return raw next-character logits for an integer token batch."""
        return self.forward_embeddings(self.embed(token_ids, observe=observe), observe=observe)


def build_model(architecture: dict[str, Any], *, seed: int | None = None) -> AevyxModel:
    """Build the original decoder or a named experimental variant."""
    if "variant" in architecture:
        from aevyx.baselines.conventional import ExperimentalDecoder

        return ExperimentalDecoder(architecture, seed=seed)
    return AevyxModel(architecture, seed=seed)
