import pytest
import torch

from aevyx.generation import generate_text
from aevyx.tokenizer import CharacterTokenizer


class FixedLogits:
    context_length = 16

    def __init__(self, choices):
        self.choices = iter(choices)
        self.windows = []

    def eval(self):
        return self

    def embed(self, ids):
        self.windows.append(ids.tolist()[0])
        return ids

    def forward_last_embeddings(self, embeddings):
        logits = torch.zeros(1, 32)
        logits[0, 30] = 10
        logits[0, next(self.choices)] = 5
        return logits


@pytest.mark.parametrize("prefix", ["", " The  Cat ", "abcdefghijklmnopqrstuvwxyz"])
def test_greedy_window_policy(prefix):
    tokenizer = CharacterTokenizer()
    model = FixedLogits([29, 27])
    result = generate_text(model, tokenizer, prefix, 2)
    assert result == tokenizer.normalize(prefix) + "?."
    prefixed = tokenizer.encode(prefix, add_bos=True)
    assert model.windows == [prefixed[-16:], (prefixed + [29])[-16:]]
    assert result == generate_text(FixedLogits([29, 27]), tokenizer, prefix, 2)


def test_eos_and_zero_budget():
    tokenizer = CharacterTokenizer()
    model = FixedLogits([31])
    assert generate_text(model, tokenizer, "abc", 100) == "abc"
    assert len(model.windows) == 1
    assert generate_text(FixedLogits([]), tokenizer, "ABC", 0) == "abc"
    with pytest.raises(ValueError, match="nonnegative"):
        generate_text(FixedLogits([]), tokenizer, "", -1)
