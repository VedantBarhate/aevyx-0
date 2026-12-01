"""Count the implemented circuit without performing cryptographic gates."""

import json
from collections import Counter

from aevyx.crypto.integer_backend.arithmetic import Arithmetic
from aevyx.crypto.integer_backend.encrypted_model import forward_words, select_words
from experiments.crypto.integer_width_analysis import ROOT, save
from experiments.crypto.stage74 import load


def estimate():
    model = load()
    bounds = json.loads((ROOT / "bounds.json").read_text())
    workloads = {}
    for length in (1, 2, 4, 8, 16):
        counts = Counter()
        phases = {}

        def phase(name):
            phases[name] = Counter()

        def gate(name, a, b=None):
            counts[name] += 1
            if phases:
                phases[next(reversed(phases))][name] += 1
            return object()

        circuit = Arithmetic(gate, lambda a: gate("NOT", a))
        limits = bounds[str(length)]
        width = limits["embedding"]["signed_width"]
        embeddings = [
            [[object() for _ in range(width)] for _ in range(8)] for _ in range(length)
        ]
        logits = forward_words(model, embeddings, limits, circuit, phase)
        forward_phases = {name: dict(data) for name, data in phases.items()}
        phases.clear()
        forward = dict(counts)
        counts.clear()
        select_words(logits, circuit)
        workloads[length] = dict(
            forward=forward,
            forward_phases=forward_phases,
            selector=dict(counts),
            logit_width=limits["head"]["signed_width"],
            affine_lanes=72 + 16 * length,
            attention_products=16 * length,
            activation_products=16,
        )
    save(ROOT / "workload.json", workloads)


if __name__ == "__main__":
    estimate()
