import numpy as np
import pytest
import torch

from aevyx.baselines.ngram import NGram
from aevyx.checkpoint import load_checkpoint, save_checkpoint
from aevyx.config import ROOT, load_config
from aevyx.generation import Decoding, generate
from aevyx.model import AevyxModel, build_model
from aevyx.tokenizer import CharacterTokenizer
from experiments.evaluate_ngram import search


def test_reference_math_and_checkpoint(tmp_path):
    config = load_config(ROOT / "configs/aevyx_ref.yaml")
    model = build_model(config["model"])
    assert sum(p.numel() for p in model.parameters()) == 1272
    original = AevyxModel()
    assert all(torch.equal(parameter, dict(model.named_parameters())[name])
               for name, parameter in original.named_parameters())
    ids = torch.tensor([[2, 4, 6, 8], [2, 4, 5, 9]])
    logits = model(ids)
    assert logits.shape == (2, 4, 32)
    torch.testing.assert_close(logits[0, :2], logits[1, :2])
    torch.testing.assert_close(model.forward_last_embeddings(model.embed(ids)), logits[:, -1])
    logits.square().mean().backward()
    assert all(p.grad is not None and p.grad.isfinite().all() for p in model.parameters())
    path = tmp_path / "ref.pt"
    save_checkpoint(path, model, torch.optim.AdamW(model.parameters()), {})
    restored, _ = load_checkpoint(path, config["model"])
    torch.testing.assert_close(restored(ids), logits)
    with pytest.raises(ValueError, match="architecture"):
        load_checkpoint(path, load_config()["model"])


def test_additive_counts_and_suffix_backoff():
    tokens = [0, 1, 0, 1, 0, 2]
    model = NGram(3, 1, 4).fit(tokens)
    assert model.probabilities([0]).tolist() == pytest.approx([1/7, 3/7, 2/7, 1/7])
    assert model.probabilities([3, 0]).tolist() == pytest.approx(model.probabilities([0]).tolist())
    assert model.probabilities([3]).sum() == pytest.approx(1)
    assert all(model.probabilities([0]) > 0)
    assert model.export() == NGram(3, 1, 4).fit(tokens).export()
    np.testing.assert_equal(NGram.restore(model.export()).probabilities([1, 0]),
                            model.probabilities([1, 0]))


def test_ngram_search_scores_identical_targets_from_training_only(tmp_path, monkeypatch):
    monkeypatch.setattr("experiments.evaluate_ngram.PROCESSED", tmp_path)
    monkeypatch.setattr("experiments.evaluate_ngram.RUNS", tmp_path)
    corpus = ["the cat.", "the dog."]
    (tmp_path / "train.txt").write_text("\n".join(corpus), encoding="utf-8")
    ids = torch.tensor([[30, 19, 7, 4], [0, 26, 2, 0]])
    targets = torch.tensor([[19, 7, 4, 26], [26, 2, 0, 19]])
    protocol = {"ngram_orders": [1, 2, 3, 4, 5], "ngram_smoothing": [.01, 1.]}
    _, result = search([(ids, targets)], protocol)
    tokenizer = CharacterTokenizer()
    stream = [token for text in corpus for token in tokenizer.encode(text, True, True)]
    for row in result["grid"]:
        model = NGram(row["order"], row["alpha"]).fit(stream)
        losses = [-np.log(model.probabilities(inputs[:i+1])[target])
                  for inputs, values in zip(ids.tolist(), targets.tolist(), strict=True)
                  for i, target in enumerate(values)]
        assert row["tokens"] == len(losses)
        assert row["loss"] == pytest.approx(np.mean(losses))


def test_ngram_seeded_generation():
    tokenizer = CharacterTokenizer()
    model = NGram(3, 1).fit(tokenizer.encode("a cat and a dog.", True, True))
    policy = Decoding("sample", seed=44)
    assert generate(model, tokenizer, "a", 16, policy=policy) == generate(
        model, tokenizer, "a", 16, policy=policy
    )
