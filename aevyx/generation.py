"""Plaintext autoregressive generation with seeded sampling."""
import math
from dataclasses import dataclass
from time import perf_counter

import torch

from aevyx.diagnostics import allowed_logits
from aevyx.model import AevyxModel
from aevyx.tokenizer import CharacterTokenizer


@dataclass(frozen=True)
class Decoding:
    """Decoding policy. Top-k precedes nucleus filtering."""

    strategy: str = "greedy"
    temperature: float = 1.0
    top_k: int | None = None
    top_p: float | None = None
    seed: int = 42

    def __post_init__(self) -> None:
        if self.strategy not in {"greedy", "sample"}:
            raise ValueError("Expected greedy or sample strategy")
        if not math.isfinite(self.temperature) or self.temperature <= 0:
            raise ValueError("Temperature must be positive and finite")
        if self.top_k is not None and (type(self.top_k) is not int or
                                       not 1 <= self.top_k < CharacterTokenizer.vocab_size):
            raise ValueError("Top-k must fit the selectable vocabulary")
        if self.top_p is not None and not 0 < self.top_p <= 1:
            raise ValueError("Top-p must be in (0, 1]")
        if self.strategy == "greedy" and (self.top_k is not None or self.top_p is not None):
            raise ValueError("Top-k and top-p require sampling")
        if type(self.seed) is not int or not 0 <= self.seed < 2**64:
            raise ValueError("Seed must be an unsigned 64-bit integer")


def sampling_distribution(logits: torch.Tensor, policy: Decoding) -> tuple[torch.Tensor, torch.Tensor]:
    """Return sorted allowed-token IDs and renormalized sampling probabilities."""
    ordered, order = torch.sort(allowed_logits(logits), descending=True, stable=True)
    order = order + (order >= CharacterTokenizer.bos_id)
    if policy.top_k is not None:
        ordered, order = ordered[:policy.top_k], order[:policy.top_k]
    probabilities = ((ordered.double() - ordered[0].double()) / policy.temperature).softmax(0)
    if policy.top_p is not None and policy.top_p < 1:
        previous_mass = torch.cat((probabilities.new_zeros(1), probabilities.cumsum(0)[:-1]))
        probabilities = probabilities.masked_fill(previous_mass >= policy.top_p, 0)
        probabilities = probabilities / probabilities.sum()
    return order, probabilities


@torch.inference_mode()
def generate(model: AevyxModel, tokenizer: CharacterTokenizer, prompt: str,
             max_new_tokens: int, *, policy: Decoding = Decoding(),
             context_limit: int | None = None, observe=None) -> tuple[str, str, bool]:
    """Return normalized full text, generated suffix, and EOS indicator."""
    if type(max_new_tokens) is not int or max_new_tokens < 0:
        raise ValueError("max_new_tokens must be a nonnegative integer")
    context = model.context_length if context_limit is None else context_limit
    if type(context) is not int or not 1 <= context <= model.context_length:
        raise ValueError("Context limit must fit the trained model")
    model.eval()
    tokens = tokenizer.encode(prompt, add_bos=True)
    start = len(tokens)
    generator = torch.Generator().manual_seed(policy.seed) if policy.strategy == "sample" else None
    eos = False
    for _ in range(max_new_tokens):
        ids = torch.tensor([tokens[-context:]], dtype=torch.long, device="cpu")
        started = perf_counter() if observe is not None else 0
        embeddings = model.embed(ids)
        embedded = perf_counter() if observe is not None else 0
        logits = model.forward_last_embeddings(embeddings)[0]
        forwarded = perf_counter() if observe is not None else 0
        if not bool(torch.isfinite(logits).all()):
            raise FloatingPointError("Non-finite generation logits")
        if generator is None:
            index = int(allowed_logits(logits).argmax())
            token = index + (index >= tokenizer.bos_id)
        else:
            order, probabilities = sampling_distribution(logits, policy)
            token = int(order[torch.multinomial(probabilities, 1, generator=generator)])
        if observe is not None:
            observe(token, ids[0], embeddings[0], logits,
                    {"embedding": embedded - started, "forward": forwarded - embedded,
                     "selection": perf_counter() - forwarded})
        if token == tokenizer.eos_id:
            eos = True
            break
        tokens.append(token)
    return tokenizer.decode(tokens), tokenizer.decode(tokens[start:]), eos


def generate_text(model: AevyxModel, tokenizer: CharacterTokenizer, prompt: str,
                  max_new_tokens: int, *, policy: Decoding = Decoding(),
                  context_limit: int | None = None) -> str:
    """Return the normalized prompt and continuation, with greedy by default."""
    return generate(model, tokenizer, prompt, max_new_tokens, policy=policy,
                    context_limit=context_limit)[0]
