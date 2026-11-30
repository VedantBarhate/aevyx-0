import pytest
import torch

from aevyx.generation import Decoding, generate, sampling_distribution
from aevyx.tokenizer import CharacterTokenizer


@pytest.mark.parametrize("kwargs", [{"temperature": 0}, {"temperature": float("inf")},
                                    {"top_k": 32}, {"top_p": 0}, {"seed": -1}])
def test_invalid_sampling(kwargs):
    with pytest.raises(ValueError):
        Decoding("sample", **kwargs)


def test_top_k_then_nucleus_and_bos_exclusion():
    logits = torch.full((32,), -10.)
    logits[[0, 1, 2, 30, 31]] = torch.tensor([3., 2., 1., 99., 0.])
    ids, probs = sampling_distribution(logits, Decoding("sample", top_k=2, top_p=.7))
    assert ids.tolist() == [0, 1]
    assert probs.tolist() == [1., 0.]
    ids, probs = sampling_distribution(logits, Decoding("sample", top_p=.8))
    assert ids[probs > 0].tolist() == [0, 1]
    assert 30 not in ids


def test_seeded_decoding_and_eos():
    class Fixed:
        context_length = 16

        def eval(self):
            return self

        def embed(self, ids):
            return ids

        def forward_last_embeddings(self, ids):
            logits = torch.zeros(1, 32)
            logits[0, 30] = 100.
            logits[0, 31] = 2.
            return logits

    tokenizer = CharacterTokenizer()
    model = Fixed()
    assert generate(model, tokenizer, "", 5) == ("", "", True)
    assert generate(model, tokenizer, "", 5, policy=Decoding("sample", top_k=1)) == ("", "", True)
    policy = Decoding("sample", seed=43)
    assert generate(model, tokenizer, "", 24, policy=policy) == generate(
        model, tokenizer, "", 24, policy=policy
    )
