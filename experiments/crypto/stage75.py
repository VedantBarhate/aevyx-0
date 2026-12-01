"""Prepare and supervise the first guarded TFHE-rs component benchmark."""

import argparse
import json
import os
import tempfile
from pathlib import Path, PureWindowsPath

from aevyx.crypto.integer_backend.model import dot, embeddings, rounded
from experiments.crypto.integer_width_analysis import FIXTURES, PREVIOUS, digest, save
from experiments.crypto.openfhe_recovery import invoke, mark
from experiments.crypto.stage74 import load

ROOT = Path("runs/stage_07_5")
BINARY = Path("native/tfhe_backend/target/release/aevyx-tfhe-backend")


def verify_preservation():
    prior = json.loads(PREVIOUS.read_text())
    if len(prior) != 114:
        raise ValueError("Unexpected preservation manifest size")
    for name, expected in prior.items():
        portable = PureWindowsPath(name).as_posix()
        if digest(portable) != expected:
            raise ValueError(f"Frozen artifact changed: {name}")
    return len(prior)


def probe_inputs(model, row):
    x = embeddings(model, row["context"])
    weights = model["tensors"]

    def projection(prefix, value):
        columns = list(zip(*weights[prefix + "w"], strict=True))
        biases = weights[prefix + "b"]
        result = [
            rounded(dot(value, column), 1 << 16) + bias
            for column, bias in zip(columns, biases, strict=True)
        ]
        return columns, biases, result

    columns, biases, query = projection("q", x[-1])
    _, _, key = projection("k", x[0])
    _, _, value = projection("v", x[0])
    expected_dot = rounded(dot(query, key), 1 << 16)
    inverse_sqrt = model["inverse_sqrt"]
    score = rounded(expected_dot * inverse_sqrt, 1 << 16)
    return dict(
        embedding=x[-1],
        columns=columns,
        biases=biases,
        expected_query=query,
        key=key,
        expected_dot=expected_dot,
        value=value[0],
        inverse_sqrt=inverse_sqrt,
        expected_weighted=rounded(score * value[0], 1 << 20),
    )


def fixture():
    row = next(
        row
        for row in json.loads(FIXTURES.read_text())
        if row["id"] == "manifests/eos/0"
    )
    return probe_inputs(load(), row)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--binary", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--public-affine", action="store_true")
    modes.add_argument("--selector", action="store_true")
    modes.add_argument("--dot-only", action="store_true")
    modes.add_argument("--arithmetic-only", type=int, choices=(1, 2, 4, 8))
    args = parser.parse_args()
    prepared = fixture()
    save(
        ROOT / "preflight.json",
        {
            "preserved": verify_preservation(),
            "pinned_tfhe": "1.4.3",
            "dot_terms": 8,
            "query_lanes": 8,
        },
    )
    if args.prepare:
        save(ROOT / "probe_fixture.json", prepared)
        return
    mode = (
        "public_affine"
        if args.public_affine
        else "selector"
        if args.selector
        else "probe"
    )
    default_binary = (
        BINARY.with_name("public_affine" if args.public_affine else "selector_probe")
        if args.public_affine or args.selector
        else BINARY
    )
    if args.dot_only:
        mode = "dot_only"
        default_binary = BINARY.with_name("dot_probe")
    binary = (args.binary or default_binary).resolve(strict=True)
    if args.arithmetic_only:
        mode = f"arithmetic_{args.arithmetic_only}"
        os.environ["RAYON_NUM_THREADS"] = str(args.arithmetic_only)
    import fcntl

    with (
        (ROOT / "native.lock").open("a") as lock,
        tempfile.TemporaryDirectory(prefix="aevyx-tfhe-probe-") as directory,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX)
        folder = Path(directory)
        path = folder / "fixture.json"
        save(path, prepared)
        command = [str(binary)] if args.selector else [str(binary), str(path)]
        if args.public_affine:
            command.append(str(folder / "public"))
        if args.arithmetic_only:
            command.append("--arithmetic-only")
        mark(folder, mode)
        try:
            payload, resources = invoke(
                "stage75-" + mode,
                folder,
                command=command,
                telemetry=ROOT / f"{mode}_status.json",
            )
            status = ROOT / f"{mode}_status.json"
            if status.exists():
                resources["monitor"] = json.loads(status.read_text())
            result = json.loads(payload)
            result["binary"] = binary.name
            result["binary_sha256"] = digest(binary)
            save(ROOT / f"{mode}_results.json", result)
            save(ROOT / f"{mode}_resources.json", resources)
        except (RuntimeError, OSError, ValueError) as exc:
            save(
                ROOT / f"{mode}_resources.json", {"completed": False, "error": str(exc)}
            )
            raise


if __name__ == "__main__":
    main()
