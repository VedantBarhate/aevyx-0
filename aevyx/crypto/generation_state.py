"""Trusted client token history for encrypted generation."""

from dataclasses import dataclass, field

import numpy as np

from aevyx.tokenizer import CHARACTERS, CharacterTokenizer


@dataclass
class GenerationState:
    """Keep complete history while taking sliding inference suffixes."""

    prompt: str
    prompt_ids: tuple[int, ...]
    budget: int
    generated: list[int] = field(default_factory=list)
    stop_reason: str | None = None

    @classmethod
    def start(cls, prompt: str, budget: int) -> "GenerationState":
        """Normalize through the tokenizer once and prefix BOS."""
        if type(budget) is not int or not 1 <= budget <= 1024:
            raise ValueError("Generation budget must be an integer from 1 to 1024")
        tokenizer = CharacterTokenizer()
        ids = tokenizer.encode(prompt, add_bos=True)
        return cls(tokenizer.decode(ids), tuple(ids), budget)

    @property
    def context(self) -> list[int]:
        """Return the current model window and preserve the full output history."""
        return [*self.prompt_ids, *self.generated][-16:]

    @property
    def continuation(self) -> str:
        """Decode visible characters verbatim."""
        return CharacterTokenizer().decode(self.generated)

    def embed(self, weights: dict) -> np.ndarray:
        """Restart learned positions at zero for every current suffix."""
        ids = self.context
        return weights["tokens"][ids] + weights["positions"][: len(ids)]

    def append(self, token: int) -> str:
        """Accept one allowed token and return its visible emission."""
        if self.stop_reason is not None:
            raise ValueError("Generation already stopped")
        if type(token) is not int or not (0 <= token < len(CHARACTERS) or token == 31):
            raise ValueError("Invalid selected token")
        self.generated.append(token)
        if token == 31:
            self.stop_reason = "eos"
            return ""
        if len(self.generated) == self.budget:
            self.stop_reason = "max_tokens"
        return CHARACTERS[token]
