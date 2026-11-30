"""Token-weighted metrics and detached numerical diagnostics."""
import math
import sys
from dataclasses import dataclass
from typing import Any

import torch
from torch import Tensor
from torch.nn import functional as F


def cross_entropy(logits: Tensor, targets: Tensor) -> Tensor:
    """Return mean next-token cross-entropy for this batch."""
    return F.cross_entropy(logits.flatten(0, -2), targets.flatten())


@dataclass
class TokenMetrics:
    """Accumulate loss and exact matches weighted by token count."""

    loss_sum: float = 0.0
    correct: int = 0
    tokens: int = 0

    @torch.no_grad()
    def update(self, loss: float, logits: Tensor, targets: Tensor) -> None:
        """Record a finite batch mean and its token count."""
        if not math.isfinite(loss):
            raise FloatingPointError(f"Non-finite cross-entropy: {loss}")
        count = targets.numel()
        self.loss_sum += loss * count
        self.correct += int((logits.argmax(dim=-1) == targets).sum())
        self.tokens += count

    def result(self) -> dict[str, Any]:
        """Return aggregate metrics with explicit perplexity-overflow handling."""
        if not self.tokens or not math.isfinite(self.loss_sum):
            raise ValueError("Metrics require a finite loss sum and at least one token")
        loss = self.loss_sum / self.tokens
        overflow = loss > math.log(sys.float_info.max)
        return dict(
            loss=loss, accuracy=self.correct / self.tokens, tokens=self.tokens,
            perplexity=None if overflow else math.exp(loss), perplexity_overflow=overflow,
            bits_per_character=loss / math.log(2),
        )


def tensor_range(tensor: Tensor) -> dict[str, float | bool | None]:
    """Summarize one detached tensor and exclude non-finite values from reductions."""
    values = tensor.detach().to(torch.float64)
    finite = torch.isfinite(values)
    all_finite = bool(finite.all())
    if not all_finite:
        values = values[finite]
    if not values.numel():
        return dict(min=None, max=None, max_abs=None, mean=None, std=None, finite=False)
    minimum, maximum = float(values.min()), float(values.max())
    return dict(min=minimum, max=maximum, max_abs=max(abs(minimum), abs(maximum)),
                mean=float(values.mean()), std=float(values.std(unbiased=False)), finite=all_finite)


def peak_memory_bytes() -> int | None:
    """Return peak process resident memory on Windows or Unix where available."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class MemoryCounters(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("page_faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "peak_working_set", "working_set", "peak_paged_pool", "paged_pool",
                    "peak_nonpaged_pool", "nonpaged_pool", "pagefile", "peak_pagefile",
                )
            ]

        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.K32GetProcessMemoryInfo.argtypes = (
            wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD,
        )
        counters = MemoryCounters(size=ctypes.sizeof(MemoryCounters))
        if kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), counters, counters.size):
            return counters.peak_working_set
        return None

    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024
