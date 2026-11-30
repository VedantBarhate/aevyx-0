"""Conventional decoder and single-factor research variants."""
from typing import Any

from torch import nn

from aevyx.model import AevyxModel

FACTORS = {
    "a": (False, False, False),
    "b": (True, False, False),
    "c": (False, True, False),
    "d": (False, False, True),
    "e": (True, True, True),
}


class ExperimentalDecoder(AevyxModel):
    """Reuse the original initialization, changing only the configured factors."""

    def __init__(self, architecture: dict[str, Any], *, seed: int | None = None) -> None:
        variant = architecture["variant"]
        if variant not in FACTORS:
            raise ValueError(f"Unknown decoder variant {variant!r}")
        softmax, gelu, normalize = FACTORS[variant]
        if architecture["layer_norm"] != normalize:
            raise ValueError("LayerNorm configuration does not match variant")
        super().__init__(architecture | {"layer_norm": False}, seed=seed)
        self.architecture["layer_norm"] = normalize
        self.block.attention.use_softmax = softmax
        self.block.use_gelu = gelu
        if normalize:
            width = architecture["embedding_dim"]
            self.block.norm1 = nn.LayerNorm(width)
            self.block.norm2 = nn.LayerNorm(width)
