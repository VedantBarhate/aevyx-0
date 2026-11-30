"""Create shifted token windows from one sentence split at a time."""

from collections.abc import Iterable
from operator import index
from pathlib import Path

import torch
from torch.utils.data import Dataset

from aevyx.tokenizer import CharacterTokenizer


class NextCharacterDataset(Dataset[tuple[torch.Tensor, torch.Tensor]]):
    """Expose full context windows over a split's BOS/EOS-delimited stream."""

    def __init__(self, sentences: Iterable[str], tokenizer: CharacterTokenizer,
                 context_length: int, stride: int = 1) -> None:
        if type(context_length) is not int or context_length < 1:
            raise ValueError("context_length must be a positive integer")
        if type(stride) is not int or stride < 1:
            raise ValueError("stride must be a positive integer")
        tokens = []
        for line_number, sentence in enumerate(sentences, 1):
            if not tokenizer.normalize(sentence):
                raise ValueError(f"Empty sentence on line {line_number}")
            try:
                tokens.extend(tokenizer.encode(sentence, add_bos=True, add_eos=True))
            except ValueError as exc:
                raise ValueError(f"Invalid sentence on line {line_number}: {exc}") from exc
        if len(tokens) <= context_length:
            raise ValueError(f"Need at least {context_length + 1} tokens, got {len(tokens)}")
        self._tokens = torch.tensor(tokens, dtype=torch.long, device="cpu")
        self.context_length = context_length
        self.stride = stride

    @classmethod
    def from_file(cls, path: str | Path, tokenizer: CharacterTokenizer,
                  context_length: int, stride: int = 1) -> "NextCharacterDataset":
        """Load a single UTF-8 split file with one sentence per line."""
        with Path(path).open(encoding="utf-8") as sentences:
            return cls(sentences, tokenizer, context_length, stride)

    def __len__(self) -> int:
        """Return the number of full windows at the configured stride."""
        return (len(self._tokens) - self.context_length - 1) // self.stride + 1

    def __getitem__(self, item: int) -> tuple[torch.Tensor, torch.Tensor]:
        """Return equal-length input and one-token-shifted target tensors."""
        position = index(item)
        if position < 0:
            position += len(self)
        if not 0 <= position < len(self):
            raise IndexError(f"Dataset index {item} out of range")
        start = position * self.stride
        window = self._tokens[start:start + self.context_length + 1].clone()
        return window[:-1], window[1:]

    def __getitems__(self, items: list[int]) -> list[tuple[torch.Tensor, torch.Tensor]]:
        """Gather a DataLoader batch using the same stride and window policy."""
        indices = torch.tensor(items, dtype=torch.long)
        indices = torch.where(indices < 0, indices + len(self), indices)
        if bool(((indices < 0) | (indices >= len(self))).any()):
            raise IndexError("Dataset batch index out of range")
        windows = self._tokens[(indices * self.stride)[:, None] + torch.arange(self.context_length + 1)]
        return list(zip(windows[:, :-1].unbind(), windows[:, 1:].unbind(), strict=True))
