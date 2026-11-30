"""Benchmark steady-state plaintext inference and end-to-end generation."""
import argparse
import json
from collections.abc import Callable
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import torch

from aevyx.generation import generate
from aevyx.baselines.ngram import NGram
from aevyx.tokenizer import CharacterTokenizer
from experiments.protocol import ORIGINAL, RUNS, context, load_research_model, record
from training.metrics import peak_memory_bytes


def measure(call: Callable, iterations: int, warmup: int) -> dict[str, Any]:
    """Return latency statistics in microseconds after untimed warm-up."""
    if iterations <= 0 or warmup < 0:
        raise ValueError("Expected positive iterations and nonnegative warmup")
    for _ in range(warmup):
        call()
    values = []
    for _ in range(iterations):
        start = perf_counter()
        call()
        values.append((perf_counter() - start) * 1e6)
    return dict(mean_us=float(np.mean(values)), median_us=float(np.median(values)),
                p95_us=float(np.percentile(values, 95)), std_us=float(np.std(values)),
                iterations=iterations, warmup=warmup)


@torch.inference_mode()
def benchmark(model, iterations: int = 100) -> dict[str, Any]:
    """Measure all fixed batch/length combinations and real greedy decoding."""
    model.eval()
    cases = {}
    for batch in (1, 8, 32):
        for length in (4, 8, 16):
            ids = torch.arange(length).repeat(batch, 1)
            embeddings = model.embed(ids)
            cases[f"{batch}x{length}"] = dict(
                embedding=measure(lambda: model.embed(ids), iterations, 15),
                full=measure(lambda: model.forward_embeddings(embeddings), iterations, 15)
                if hasattr(model, "forward_embeddings") else None,
                final=measure(lambda: model.forward_last_embeddings(embeddings), iterations, 15),
            )
    tokenizer = CharacterTokenizer()

    def decode():
        return generate(model, tokenizer, "the sky is", 64)

    generated = len(decode()[1])
    generation = measure(decode, 20, 5)
    return dict(cases=cases, generation=generation, generated_characters=generated,
                characters_per_second=generated * 1e6 / generation["mean_us"],
                peak_process_memory_bytes=peak_memory_bytes(),
                raw_weight_bytes=sum(p.numel()*p.element_size() for p in model.parameters())
                if hasattr(model, "parameters") else None)


def main() -> None:
    """Benchmark one neural checkpoint or the selected statistical model."""
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--checkpoint", type=Path)
    choice.add_argument("--ngram", action="store_true")
    parser.add_argument("--output", default="benchmarks/manual.json")
    args = parser.parse_args()
    _, _, digest = context()
    if args.ngram:
        checkpoint = RUNS / "ngram/model.json"
        model = NGram.restore(json.loads(checkpoint.read_text(encoding="utf-8")))
    else:
        checkpoint = (args.checkpoint or ORIGINAL).resolve()
        model = load_research_model(checkpoint)
    results = benchmark(model)
    results["isolated_process"] = True
    record(args.output, results, digest, checkpoint)
    print(results["generation"])


if __name__ == "__main__":
    main()
