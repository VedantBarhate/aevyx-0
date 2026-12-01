"""Guarded evaluation of frozen affine outputs and native signed arithmetic."""

import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path
from time import monotonic

from aevyx.crypto.integer_backend.arithmetic import Arithmetic
from aevyx.crypto.integer_backend.model import dot, embeddings, rounded
from aevyx.crypto.integer_selection import bits, decode
from aevyx.crypto.openfhe_backend.context import backend
from experiments.crypto.integer_width_analysis import FIXTURES, ROOT, digest, save
from experiments.crypto.openfhe_recovery import invoke, mark
from experiments.crypto.stage73 import PIN


def load():
    archive = ROOT / "model.json"
    identity = json.loads((ROOT / "model_identity.json").read_text())["sha256"]
    if digest(archive) != identity:
        raise ValueError("Quantized model identity mismatch")
    return json.loads(archive.read_text())


def native(folder, target, arithmetic_only=False):
    model = load()
    fixture = next(
        row
        for row in json.loads(FIXTURES.read_text())
        if row["id"] == "manifests/eos/0"
    )
    limits = json.loads((ROOT / "bounds.json").read_text())["16"]
    fraction = model["fractional"]
    fhe = backend(PIN)
    mark(folder, "native-keygen")
    started = monotonic()
    cc = fhe.BinFHEContext()
    cc.GenerateBinFHEContext(fhe.STD128)
    secret = cc.KeyGen()
    cc.BTKeyGen(secret)
    report = dict(
        package=PIN,
        security="STD128",
        fixture=fixture["id"],
        keygen_seconds=monotonic() - started,
        operations={},
    )
    mark(folder, "measure-evaluation-key")
    archive = folder / "evaluation.bin"
    if not fhe.SerializeToFile(str(archive), cc.GetBTKey(), fhe.BINARY):
        raise RuntimeError("Evaluation key serialization failed")
    report["evaluation_key_bytes"] = archive.stat().st_size
    archive.unlink()
    calls = Counter()

    def gate(name, left, right):
        calls[name] += 1
        return cc.EvalBinGate(getattr(fhe, name), left, right)

    def negate(bit):
        calls["NOT"] += 1
        return cc.EvalNOT(bit)

    arithmetic = Arithmetic(gate, negate)

    def encrypt(code, width):
        return [cc.Encrypt(secret, b) for b in bits(code, width)]

    def run(name, operation, expected):
        mark(folder, name)
        calls.clear()
        start = monotonic()
        encrypted = operation()
        result = dict(gates=dict(calls), seconds=monotonic() - start)
        mark(folder, "verify-" + name)
        result["exact"] = (
            decode(
                [x if type(x) is int else cc.Decrypt(secret, x, 4) for x in encrypted],
                signed=True,
            )
            == expected
        )
        report["operations"][name] = result
        save(target, report)
        if not result["exact"]:
            raise ValueError(f"Native final output mismatch: {name}")

    if not arithmetic_only:
        words = embeddings(model, fixture["context"])
        x = words[-1]
        enc = [encrypt(code, limits["embedding"]["signed_width"]) for code in x]
        weights = model["tensors"]
        column = [row[0] for row in weights["qw"]]
        bias = weights["qb"][0]
        run(
            "query-lane-0",
            lambda: arithmetic.affine_lane(
                enc, column, bias, limits["q_raw"]["signed_width"], fraction
            ),
            rounded(dot(x, column), 1 << fraction) + bias,
        )
    a, b = encrypt(-21, 6), encrypt(8, 6)
    if arithmetic_only:
        run("signed-add", lambda: arithmetic.add(a, b), -13)
        run("signed-subtract", lambda: arithmetic.subtract(a, b), -29)
        run("signed-square", lambda: arithmetic.square(a), 441)
    else:
        run("signed-product", lambda: arithmetic.multiply(a, b), -168)
    product = encrypt(-168, 12)
    run("negative-half-to-even", lambda: arithmetic.rescale(product, 4), -10)
    report["completed"] = True
    save(target, report)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--child", type=Path)
    parser.add_argument("--arithmetic-only", action="store_true")
    args = parser.parse_args()
    target = ROOT / ("native_arithmetic" if args.arithmetic_only else "native")
    if args.child:
        native(args.child, target / "results.json", args.arithmetic_only)
        return
    target.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="aevyx-stage74-") as temp:
            command = [
                sys.executable,
                "-m",
                "experiments.crypto.stage74",
                "--child",
                temp,
            ]
            if args.arithmetic_only:
                command.append("--arithmetic-only")
            _, process = invoke(
                "stage74", Path(temp), command=command, telemetry=target / "status.json"
            )
        process["completed"] = True
    except (RuntimeError, OSError) as exc:
        process = dict(completed=False, error=str(exc))
    save(target / "resources.json", process)
    print(json.dumps(process, indent=2))


if __name__ == "__main__":
    main()
