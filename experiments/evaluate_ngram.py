"""Select order and additive smoothing against transformer target positions."""
from time import perf_counter
from typing import Any

import numpy as np
import torch

from aevyx.baselines.ngram import NGram
from aevyx.checkpoint import write_json
from aevyx.tokenizer import CharacterTokenizer
from experiments.protocol import RUNS
from scripts.prepare_dataset import PROCESSED


def validation_counts(model: NGram, batches):
    """Yield suffix counts and identical flattened targets at each context order."""
    inputs, targets = zip(*batches, strict=True)
    ids = np.concatenate(inputs)
    target = np.concatenate(targets).ravel()
    width = ids.shape[1]
    available = np.broadcast_to(np.arange(1, width + 1), ids.shape).ravel()
    codes = np.zeros(ids.shape, dtype=np.int64)
    vocab = model.vocab_size
    best_counts = np.broadcast_to(model.counts[0][()], (len(target), vocab)).copy()
    for length in range(model.order):
        if length:
            shift = length - 1
            codes[:, shift:] += ids[:, :width-shift] * vocab**shift
            contexts, inverse = np.unique(codes, return_inverse=True)
            lookup = np.zeros((len(contexts), vocab), dtype=np.int64)
            for i, code in enumerate(contexts):
                key = tuple(int((code // vocab**power) % vocab) for power in reversed(range(length)))
                if key in model.counts[length]:
                    lookup[i] = model.counts[length][key]
            counts = lookup[inverse.ravel()]
            found = (available >= length) & (counts.sum(-1) > 0)
            best_counts[found] = counts[found]
        yield length + 1, best_counts, target


def validation_log_probabilities(model: NGram, batches) -> torch.Tensor:
    """Return the selected model's smoothed log probabilities on every target."""
    for order, counts, _ in validation_counts(model, batches):
        if order == model.order:
            total = counts.sum(-1, keepdims=True) + model.alpha * model.vocab_size
            return torch.from_numpy(np.log((counts + model.alpha) / total))
    raise ValueError("No selected validation counts")


def search(batches, protocol: dict[str, Any]) -> tuple[NGram, dict[str, Any]]:
    """Fit training-only statistics and score the complete validation token grid."""
    start = perf_counter()
    tokenizer = CharacterTokenizer()
    training = (PROCESSED / "train.txt").read_text(encoding="utf-8").splitlines()
    stream = (token for sentence in training for token in tokenizer.encode(sentence, True, True))
    model = NGram(max(protocol["ngram_orders"]), 1.).fit(stream)
    results = []
    for order, best_counts, target in validation_counts(model, batches):
        if order not in protocol["ngram_orders"]:
            continue
        correct = float(np.mean(best_counts.argmax(-1) == target))
        support = best_counts.sum(-1)
        hits = best_counts[np.arange(len(target)), target]
        for alpha in protocol["ngram_smoothing"]:
            loss = float(-np.log((hits + alpha) / (support + alpha * 32)).mean())
            results.append(dict(order=order, alpha=alpha, loss=loss, accuracy=correct,
                                perplexity=float(np.exp(loss)), bits_per_character=float(loss / np.log(2)),
                                tokens=len(target)))
    best = min(results, key=lambda row: row["loss"])
    selected = NGram(best["order"], best["alpha"])
    selected.counts = model.counts[:selected.order]
    path = RUNS / "ngram" / "model.json"
    write_json(path, selected.export())
    return selected, dict(grid=results, selected=best, model_storage_bytes=path.stat().st_size,
                          seconds=perf_counter()-start)
