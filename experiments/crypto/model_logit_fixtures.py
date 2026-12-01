"""Freeze natural and synthetic trusted-client logit fixtures for Stage 7."""

import json
from pathlib import Path

import numpy as np

from aevyx.crypto.generation_state import GenerationState
from aevyx.crypto.weights import load_bundle, reference

ELIGIBLE = (*range(30), 31)


def eligible_order(logits):
    """Return eligible IDs in descending score order, breaking ties by lower ID."""
    if len(logits) != 32 or not all(np.isfinite(logits)):
        raise ValueError("Expected 32 finite logits")
    return sorted(ELIGIBLE, key=lambda i: (-logits[i], i))


def fixtures():
    client, decoder = load_bundle("client"), load_bundle("original")
    natural = {}
    for source, field in (
        ("runs/stage_05/manifest.json", "fixtures"),
        ("runs/stage_06/manifests/public.json", "cases"),
        ("runs/stage_06/manifests/extended.json", "cases"),
    ):
        manifest = json.loads(Path(source).read_text(encoding="utf-8"))
        for i, case in enumerate(manifest[field]):
            state = GenerationState.start(case["prompt"], case.get("budget", 1))
            for step in range(state.budget):
                key = tuple(state.context)
                logits = reference(state.embed(client), decoder).tolist()
                order = eligible_order(logits)
                natural.setdefault(
                    key,
                    row(
                        "natural",
                        f"{Path(source).parent.name}/{case.get('id', i)}/{step}",
                        logits,
                        state.prompt,
                        key,
                    ),
                )
                if order[0] == 31:
                    break
                state.append(order[0])
    cases = []
    for name, first, second, a, b, bos, floor in (
        ("letters", 0, 5, 4, 2, -10, -8),
        ("punctuation", 29, 27, 4, 2, -10, -8),
        ("eos", 31, 4, 6, 3, -10, -8),
        ("negative-only", 13, 20, -2, -3, -6, -9),
        ("tie", 2, 11, 6, 6, -10, -8),
        ("tie-eos", 29, 31, 6, 6, -10, -8),
        ("reverse-layout", 28, 1, 8, 7, -10, -8),
        ("zero-max", 6, 3, 0, -1, -10, -8),
        ("mixed-sign", 25, 0, 10, -1, -120, -8),
        ("space", 26, 29, 10, 9, -10, -8),
        ("bos-highest", 4, 31, 5, 2, 60, -8),
        ("bos-highest-eos", 31, 29, 5, 2, 60, -8),
        ("large-range", 7, 3, 120, -110, -120, -120),
        ("near-tie-4e-3", 31, 4, 5.004, 5, -10, -8),
        ("near-tie-1e-4", 31, 4, 5.0001, 5, -10, -8),
        ("near-tie-1e-6", 31, 4, 5.000001, 5, -10, -8),
    ):
        logits = [float(floor)] * 32
        logits[first], logits[second], logits[30] = float(a), float(b), float(bos)
        cases.append(row("synthetic" if len(cases) < 10 else "stress", name, logits))
    return [*natural.values(), *cases]


def row(group, name, logits, prompt=None, context=None):
    order = eligible_order(logits)
    first, second = order[:2]
    return dict(
        group=group,
        id=name,
        logits=logits,
        expected=first,
        margin=logits[first] - logits[second],
        prompt=prompt,
        context=context,
    )


def main():
    records = fixtures()
    output = Path("runs/stage_07/manifests/logits.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(records, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(
        {
            group: sum(r["group"] == group for r in records)
            for group in ("natural", "synthetic", "stress")
        }
    )


if __name__ == "__main__":
    main()
