from math import log

import pytest
import torch

from benchmarks.plaintext_inference import measure
from experiments.evaluate_context import evaluate_context
from experiments.evaluate_generation import edit_distance, quality


def test_benchmark_measure_schema():
    calls = []
    row = measure(lambda: calls.append(1), 4, 3)
    assert len(calls) == 7 and row["iterations"] == 4 and row["warmup"] == 3
    assert all(row[key] >= 0 for key in ("mean_us", "median_us", "p95_us", "std_us"))


def test_context_same_targets_and_suffixes():
    class Predictor:
        context_length = 4

        def eval(self):
            return self

        def embed(self, ids):
            observed.append(ids.tolist())
            return ids

        def forward_last_embeddings(self, ids):
            values = torch.zeros(len(ids), 32)
            values[:, 2] = 1.
            return values

    observed = []
    inputs, targets = torch.tensor([[0, 1, 2, 3]]), torch.tensor([[4, 5, 6, 2]])
    rows = evaluate_context(Predictor(), [(inputs, targets)], [1, 4])
    assert observed == [[[3]], [[0, 1, 2, 3]]]
    assert rows["1"]["tokens"] == rows["4"]["tokens"] == 1
    assert rows["1"]["accuracy"] == rows["4"]["accuracy"] == 1
    assert rows["4"]["loss"] == pytest.approx(log(31+torch.e)-1)


def test_generation_quality_denominators():
    rows = [{"suffix": " cat cat.", "output": "a cat cat.", "eos": True, "reference": " cat."},
            {"suffix": " xx", "output": "a xx", "eos": False, "reference": None}]
    result = quality(rows, {"cat"}, {"a cat cat."})
    assert result["known_word_ratio"] == pytest.approx(2/3)
    assert result["repeated_word_rate"] == 1
    assert result["eos_rate"] == result["training_duplication_rate"] == .5
    assert result["mean_edit_distance"] == 4 == edit_distance(" cat cat.", " cat.")
