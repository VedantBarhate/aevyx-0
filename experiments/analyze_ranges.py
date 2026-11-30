"""Characterize deterministic validation samples at length 16 and length 4."""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from typing import Any

import torch

from aevyx.diagnostics import distribution, margin_analysis
from aevyx.model import AevyxModel
from experiments.analyze_attention import attention_summary


@torch.inference_mode()
def characterize(model: AevyxModel, batches, protocol: dict[str, Any]) -> dict[str, Any]:
    """Run exact summaries over a systematic subset and margins over all validation windows."""
    model.eval()
    fixed, short = defaultdict(list), defaultdict(list)
    logits = []
    reference = None

    def collect(bucket):
        def observe(name, tensor):
            bucket[name].append(tensor.detach().clone())
        return observe

    for index, (ids, _) in enumerate(batches):
        if index % protocol["diagnostic_interval"] == 0:
            outputs = model(ids, observe=collect(fixed))
            shortened = ids[:, -4:]
            observe = collect(short)
            model.forward_last_embeddings(model.embed(shortened, observe=observe), observe=observe)
            if reference is None:
                fp64 = deepcopy(model).double()
                expected = fp64(ids)
                reference = dict(full_float32_vs_float64_max_abs=float((outputs - expected).abs().max()),
                                 final_float32_vs_float64_max_abs=float(
                                     (model.forward_last_embeddings(model.embed(shortened)) -
                                      fp64.forward_last_embeddings(fp64.embed(shortened))).abs().max()))
        else:
            outputs = model(ids)
        logits.append(outputs.flatten(0, 1))
    thresholds = protocol["magnitude_thresholds"]
    fixed = {name: torch.cat(values) for name, values in fixed.items()}
    short = {name: torch.cat(values) for name, values in short.items()}
    return dict(
        sampled_batches=len(range(0, len(batches), protocol["diagnostic_interval"])),
        fixed={name: distribution(values, thresholds) for name, values in fixed.items()},
        short={name: distribution(values, thresholds) for name, values in short.items()},
        weights={n: distribution(p, thresholds) for n, p in model.named_parameters()},
        float64_reference=reference,
        attention=attention_summary(fixed, not model.block.attention.use_softmax),
        short_attention=attention_summary(short, not model.block.attention.use_softmax),
        margins=margin_analysis(torch.cat(logits), protocol["perturbation_scales"], 42),
    )


def main() -> None:
    """Characterize a trusted Stage 3 checkpoint against validation."""
    import argparse

    from experiments.protocol import ORIGINAL, context, load_research_model, record, settings

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=ORIGINAL)
    parser.add_argument("--output", default="numerical_ranges/manual.json")
    args = parser.parse_args()
    _, loader, digest = context()
    checkpoint = args.checkpoint.resolve()
    record(args.output, characterize(load_research_model(checkpoint), loader, settings()),
           digest, checkpoint)


if __name__ == "__main__":
    main()
