"""Additive smoothing with longest observed suffix backoff."""
import numpy as np
import torch


class NGram:
    """Store a next-token count vector for each observed context."""

    def __init__(self, order: int, alpha: float, vocab_size: int = 32) -> None:
        if not 1 <= order <= 5 or not np.isfinite(alpha) or alpha <= 0:
            raise ValueError("Expected order in [1, 5] and positive finite smoothing")
        self.order, self.alpha, self.vocab_size = order, alpha, vocab_size
        self.context_length = 16
        self.counts = [{} for _ in range(order)]

    def fit(self, tokens) -> "NGram":
        """Fit only the supplied token stream."""
        self.counts = [{} for _ in range(self.order)]
        prefix = []
        for token in tokens:
            if not 0 <= token < self.vocab_size:
                raise ValueError("Invalid training token")
            for length, table in enumerate(self.counts[:len(prefix)+1]):
                key = tuple(prefix[len(prefix)-length:])
                if key not in table:
                    table[key] = np.zeros(self.vocab_size, dtype=np.int64)
                table[key][token] += 1
            prefix = [*prefix, token][-self.order+1:] if self.order > 1 else []
        return self

    def probabilities(self, prefix) -> np.ndarray:
        """Return a probability for every token, including unseen characters."""
        suffix = tuple(prefix)[-self.order+1:] if self.order > 1 else ()
        for length in range(len(suffix), -1, -1):
            counts = self.counts[length].get(suffix[len(suffix)-length:])
            if counts is not None:
                return (counts + self.alpha) / (counts.sum() + self.alpha*self.vocab_size)
        return np.full(self.vocab_size, 1/self.vocab_size)

    def eval(self) -> "NGram":
        return self

    def embed(self, ids: torch.Tensor) -> torch.Tensor:
        return ids

    def forward_last_embeddings(self, ids: torch.Tensor) -> torch.Tensor:
        return torch.from_numpy(np.log(np.stack([self.probabilities(row) for row in ids.tolist()])))

    def export(self) -> dict:
        """Serialize counts in stable context order."""
        return dict(order=self.order, alpha=self.alpha, vocab=self.vocab_size,
                    counts=[[list(key), counts.tolist()] for table in self.counts
                            for key, counts in sorted(table.items())])

    @classmethod
    def restore(cls, data: dict) -> "NGram":
        """Restore an exported count model."""
        model = cls(data["order"], data["alpha"], data["vocab"])
        for key, counts in data["counts"]:
            model.counts[len(key)][tuple(key)] = np.asarray(counts, dtype=np.int64)
        return model
