"""Public-only row-wise encrypted final-query inference."""

from time import perf_counter

import numpy as np

from aevyx.crypto.diagnostics import cipher_metadata
from aevyx.crypto.weights import DERIVED, validate


class EncryptedOperationError(RuntimeError):
    """An evaluator operation failed with its preceding native diagnostics."""

    def __init__(self, message: str, trace: list[dict]) -> None:
        super().__init__(message)
        self.trace = trace


class EncryptedAevyxModel:
    """Execute the fused decoder with ciphertext operands throughout."""

    def __init__(self, evaluator, weights: dict) -> None:
        validate(weights, DERIVED)
        if (
            evaluator.context.has_secret_key()
            or not evaluator.context.has_galois_keys()
            or not evaluator.context.has_relin_keys()
        ):
            raise ValueError("Expected a public context with evaluation keys")
        if evaluator.profile.capacity < 32:
            raise ValueError("Profile cannot hold the logit vector")
        self.evaluator, self.weights = evaluator, weights
        self.projections = {}
        for name in ("q", "k", "v", "o", "up", "fused", "head"):
            w = weights[name + "w"]
            padded = np.zeros((32, 32))
            padded[: w.shape[0], : w.shape[1]] = w
            if name not in {"fused", "head"}:
                if name != "o":
                    padded[8, : w.shape[1]] = weights[name + "b"]
            self.projections[name] = padded.tolist()
        residual = np.zeros((32, 32))
        residual[:9, :9] = np.eye(9)
        residual[8, :8] = weights["ob"]
        self.residual = residual.tolist()
        reduction = np.zeros((32, 32))
        reduction[:8, :8] = 1.0
        self.reduction = reduction.tolist()

    def forward_last_encrypted(self, rows):
        """Return one encrypted logit packet and native operation traces."""
        if not 1 <= len(rows) <= 16 or any(row.length != 32 for row in rows):
            raise ValueError("Expected 1–16 encrypted embedding carriers of width 32")
        for row in rows:
            row.check(self.evaluator.session, self.evaluator.profile.name, 32)
        trace = []
        context = self.evaluator.context

        def run(name, fn, *args):
            before = [
                cipher_metadata(a, context) for a in args if hasattr(a, "ciphertext")
            ]
            start = perf_counter()
            try:
                y = fn(*args)
            except (ValueError, RuntimeError) as exc:
                raise EncryptedOperationError(
                    f"{name}: {exc}",
                    [*trace, dict(operation=name, inputs=before, error=str(exc))],
                ) from exc
            trace.append(
                dict(
                    operation=name,
                    seconds=perf_counter() - start,
                    size=y.size(),
                    inputs=before,
                    **cipher_metadata(y, context),
                )
            )
            return y

        def project(name, x):
            return run(name, lambda a: a.mm(self.projections[name]), x)

        last = run("load", self.evaluator.load, rows[-1])
        q = project("q", last)
        accumulated = None
        for index, row in enumerate(rows):
            x = (
                last
                if index == len(rows) - 1
                else run("load", self.evaluator.load, row)
            )
            k, v = project("k", x), project("v", x)
            products = run("score_products", lambda a, b: a * b, q, k)
            score = run("packed_score_reduce", lambda a: a.mm(self.reduction), products)
            weighted = run("weighted_value", lambda a, b: a * b, v, score)
            accumulated = (
                weighted
                if accumulated is None
                else run("aggregate", lambda a, b: a + b, accumulated, weighted)
            )
        residual = run("residual_affine", lambda a: a.mm(self.residual), last)
        h = run(
            "attention_residual",
            lambda a, b: a + b,
            project("o", accumulated),
            residual,
        )
        t = project("up", h)
        u = run(
            "quadratic_residual",
            lambda a, b: a + b,
            run("square", lambda a: a.square(), t),
            t,
        )
        p = project("fused", u)
        r = project("head", h)
        logits = run("head_residual", lambda a, b: a + b, p, r)
        logits = run("bias", lambda a: a + self.weights["fusedb"].tolist(), logits)
        start = perf_counter()
        packet = self.evaluator.export(logits)
        trace.append(
            dict(
                operation="serialize",
                seconds=perf_counter() - start,
                size=packet.length,
            )
        )
        return packet, trace
