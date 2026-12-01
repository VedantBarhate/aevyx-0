"""Float64 feasibility checks for attention reassociation and position changes."""

import numpy as np

from aevyx.crypto.generation_state import GenerationState
from aevyx.crypto.weights import load_bundle
from experiments.crypto.stage6 import prepare, save


def main() -> None:
    """Verify algebra across all lengths while keeping the native graph unchanged."""
    weights = load_bundle("evaluator")
    rng = np.random.default_rng(42)
    rows = []
    for context in range(1, 17):
        for magnitude in (1.0, 4.0):
            x = rng.uniform(-magnitude, magnitude, (context, 8))
            q = x[-1] @ weights["qw"] + weights["qb"]
            k = x @ weights["kw"] + weights["kb"]
            v = x @ weights["vw"] + weights["vb"]
            direct = (k @ q) @ v
            reassociated = q @ np.einsum("ti,tj->ij", k, v)
            np.testing.assert_allclose(direct, reassociated, atol=1e-9, rtol=1e-9)
            rows.append(
                dict(
                    context=context,
                    magnitude=magnitude,
                    max_error=float(np.max(np.abs(direct - reassociated))),
                )
            )
    save(
        "associative_attention/float64",
        dict(
            seed=42,
            rows=rows,
            operation_plan="A packed 8x8 outer-product accumulator requires row/feature replication and reductions. Native depth, memory and latency remain unmeasured.",
            encrypted_candidate_executed=False,
        ),
    )

    client = load_bundle("client")
    position = client["positions"]
    prompt = next(row["prompt"] for row in prepare() if row["id"] == "slide")
    state = GenerationState.start(prompt, 4)
    cache = []
    for _ in range(3):
        old = state.embed(client)
        state.append(0)
        new = state.embed(client)
        retained = len(new) - 1
        offset = len(old) - retained
        delta = position[:retained] - position[offset : offset + retained]
        row = dict(previous=len(old), current=len(new), shift=offset)
        for name in ("k", "v"):
            w, b = weights[name + "w"], weights[name + "b"]
            actual = new[:retained] @ w + b
            previous = old[offset:] @ w + b
            updated = previous + delta @ w
            np.testing.assert_allclose(actual, updated, atol=1e-9, rtol=1e-9)
            row[name] = dict(
                naive_max_error=float(np.max(np.abs(previous - actual))),
                corrected_max_error=float(np.max(np.abs(updated - actual))),
            )
        cache.append(row)
    save(
        "caching/position_deltas",
        dict(
            rows=cache,
            encrypted_candidate_executed=False,
            risk="Cache reuse exposes row linkage. Periodic plaintext corrections must preserve all physical slots. A corrective rescaling step would exceed the measured budget.",
        ),
    )
    save(
        "packing/assessment",
        dict(
            baseline=dict(logical_carrier_width=32, rows_at_full_context=16),
            alternatives=[
                "Feature-wise carriers",
                "Multiple rows per ciphertext",
                "Packed attention summary",
            ],
            selected="Stage 5 periodic row carriers",
            reason="The alternatives require validated affine isolation, periodic bias handling and reductions before any throughput claim.",
            encrypted_candidate_executed=False,
        ),
    )
    print("Float64 reassociation and position-delta checks passed.")


if __name__ == "__main__":
    main()
