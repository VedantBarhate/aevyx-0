"""Plaintext tensor summaries and greedy logit sensitivity."""
from collections.abc import Iterable
from math import isfinite
from typing import Any

import numpy as np
import torch
from torch import Tensor

from aevyx.tokenizer import CharacterTokenizer


def distribution(values: Tensor, thresholds: Iterable[float] = ()) -> dict[str, Any]:
    """Summarize finite values in the supplied sample."""
    array = values.detach().cpu().numpy().astype(np.float64).ravel()
    finite = array[np.isfinite(array)]
    result = dict(count=array.size, nonfinite=array.size - finite.size)
    if not finite.size:
        return result
    absolute = np.abs(finite)
    return dict(**result, min=float(finite.min()), max=float(finite.max()),
                mean=float(finite.mean()), std=float(finite.std()),
                rms=float(np.sqrt(np.mean(finite**2))), max_abs=float(absolute.max()),
                percentiles={str(p): float(np.percentile(absolute, p)) for p in (50, 95, 99, 99.9)},
                exceed={str(t): float(np.mean(absolute > t)) for t in thresholds})


def allowed_logits(logits: Tensor) -> Tensor:
    """Exclude BOS while retaining EOS as the last selectable entry."""
    bos = CharacterTokenizer.bos_id
    return torch.cat((logits[..., :bos], logits[..., bos + 1:]), dim=-1)


def margin_analysis(logits: Tensor, scales: Iterable[float], seed: int) -> dict[str, Any]:
    """Report top-two gaps and agreement under bounded uniform perturbations."""
    scales = tuple(scales)
    if any(not isfinite(scale) or scale < 0 for scale in scales):
        raise ValueError("Perturbation scales must be finite and nonnegative")
    logits = allowed_logits(logits.detach().cpu()).reshape(-1, CharacterTokenizer.vocab_size - 1)
    if not bool(torch.isfinite(logits).all()) or logits.shape[0] == 0:
        raise ValueError("Margin analysis requires nonempty finite logits")
    winners = logits.argmax(-1)
    leading = logits.topk(2, dim=-1).values
    margins = (leading[:, 0] - leading[:, 1]).numpy()
    generator = torch.Generator().manual_seed(seed)
    agreement = {}
    for scale in scales:
        noise = (torch.rand(logits.shape, generator=generator, dtype=logits.dtype) * 2 - 1) * scale
        agreement[str(scale)] = float(((logits + noise).argmax(-1) == winners).double().mean())
    return dict(count=len(margins), min=float(margins.min()),
                percentiles={str(p): float(np.percentile(margins, p))
                             for p in (1, 5, 10, 25, 50, 75, 95, 99)},
                near_tied=float(np.mean(margins < .001)),
                below={str(t): float(np.mean(margins < t)) for t in (.0001, .001, .01, .1, 1.)},
                perturbation_agreement=agreement,
                guaranteed_fraction={str(t): float(np.mean(margins > 2*t)) for t in scales})
