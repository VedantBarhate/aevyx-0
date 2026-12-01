"""Export the frozen parameters and verify fixed-point accuracy and widths."""

import hashlib
import json
from fractions import Fraction
from pathlib import Path

from aevyx.crypto.integer_backend.model import (
    Interval,
    embedding_bounds,
    embeddings,
    forward,
)
from aevyx.crypto.integer_selection import ELIGIBLE

ROOT = Path("runs/stage_07_4")
FIXTURES = Path("runs/stage_07/manifests/logits.json")
PREVIOUS = Path("runs/stage_07_3/preservation/hashes.json")
FRACTIONAL = 16


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def verify():
    files = json.loads(PREVIOUS.read_text())
    assert len(files) == 114
    for path, expected in files.items():
        if digest(path) != expected:
            raise ValueError(f"Frozen artifact changed: {path}")
    return len(files)


def export(client, original, fractional):
    import math

    from aevyx.crypto.weights import CHECKPOINT_SHA, DIRECTORY

    scale = 1 << fractional

    def encode(array):
        if array.ndim == 0:
            return round(Fraction(float(array)) * scale)
        return [encode(item) for item in array]

    tensors = {name: encode(array) for name, array in (client | original).items()}
    return dict(
        version=1,
        checkpoint=CHECKPOINT_SHA,
        source={k: digest(DIRECTORY / (k + ".npz")) for k in ("client", "original")},
        fractional=fractional,
        encoding="signed integers, nearest even",
        inverse_sqrt=round(Fraction(1 / math.sqrt(8)) * scale),
        context_divisor=16,
        activation_divisor=8,
        shapes={k: list(v.shape) for k, v in (client | original).items()},
        tensors=tensors,
    )


def bounds(model):
    all_lengths = {}
    for length in range(1, 17):
        limits = {}

        def observe(name, value):
            previous = limits.get(name, value)
            limits[name] = Interval(
                min(previous.low, value.low), max(previous.high, value.high)
            )
            return value

        x = embedding_bounds(model, length)
        for row in x:
            for value in row:
                observe("embedding", value)
        forward(model, x, observe)
        all_lengths[length] = {
            k: dict(low=v.low, high=v.high, signed_width=v.width)
            for k, v in limits.items()
        }
    return all_lengths


def prepare():
    from aevyx.crypto.weights import load_bundle, reference as float_reference
    from experiments.crypto.fixed_point_analysis import integer_forward

    preserved = verify()
    client, original = load_bundle("client"), load_bundle("original")
    fixtures = [r for r in json.loads(FIXTURES.read_text()) if r["group"] == "natural"]
    float_logits = {}
    for fixture in fixtures:
        tokens = fixture["context"]
        result = float_reference(
            client["tokens"][tokens] + client["positions"][: len(tokens)], original
        )
        if max(ELIGIBLE, key=lambda i: (result[i], -i)) != fixture["expected"]:
            raise ValueError(f"Recomputed Float64 winner differs for {fixture['id']}")
        if (
            max(
                abs(float(a) - b)
                for a, b in zip(result, fixture["logits"], strict=True)
            )
            > 1e-10
        ):
            raise ValueError(f"Recomputed Float64 logits differ for {fixture['id']}")
        float_logits[fixture["id"]] = result
    results = {}
    for precision in (8, 12, FRACTIONAL, 20):
        model = export(client, original, precision)
        rows = []
        for fixture in fixtures:
            tokens = fixture["context"]
            logits = forward(model, embeddings(model, tokens))
            reference, _ = integer_forward(client, original, tokens, precision)
            if logits != reference.tolist():
                raise ValueError(f"Independent references differ for {fixture['id']}")
            winner = max(ELIGIBLE, key=lambda i: (logits[i], -i))
            rows.append(
                dict(
                    fixture=fixture["id"],
                    winner=winner,
                    float64=fixture["expected"],
                    max_error=max(
                        abs(q / (1 << precision) - v)
                        for q, v in zip(
                            logits, float_logits[fixture["id"]], strict=True
                        )
                    ),
                )
            )
        results[precision] = dict(
            rows=rows,
            agreement=sum(r["winner"] == r["float64"] for r in rows),
            maximum_error=max(r["max_error"] for r in rows),
        )
        if precision == FRACTIONAL:
            archive = ROOT / "model.json"
            save(archive, model)
            save(ROOT / "model_identity.json", {"sha256": digest(archive)})
            save(ROOT / "bounds.json", bounds(model))
    save(ROOT / "reference.json", dict(preserved=preserved, precisions=results))


if __name__ == "__main__":
    prepare()
