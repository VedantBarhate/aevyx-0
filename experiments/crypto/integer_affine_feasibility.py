"""Verify one frozen query lane in a fresh native process."""

import json
import sys
import tempfile
from pathlib import Path
from time import monotonic

from aevyx.crypto.integer_backend.arithmetic import Arithmetic
from aevyx.crypto.integer_backend.model import dot, embeddings, rounded
from aevyx.crypto.integer_selection import bits, decode
from aevyx.crypto.openfhe_backend.context import backend
from experiments.crypto.integer_width_analysis import FIXTURES, ROOT, save
from experiments.crypto.openfhe_recovery import invoke, mark
from experiments.crypto.public_integer_selection import load as restore
from experiments.crypto.public_integer_selection import write
from experiments.crypto.stage73 import PIN
from experiments.crypto.stage74 import load

TARGET = ROOT / "public_affine"


def parameters():
    model = load()
    limit = json.loads((ROOT / "bounds.json").read_text())["16"]
    tensors = model["tensors"]
    return (
        model,
        [row[0] for row in tensors["qw"]],
        tensors["qb"][0],
        limit["embedding"]["signed_width"],
        limit["q_raw"]["signed_width"],
    )


def names(width):
    return [[f"input-{i}-{j}.bin" for j in range(width)] for i in range(8)]


def worker(folder):
    model, weights, bias, input_width, accumulator_width = parameters()
    word_names = names(input_width)
    inputs = {
        "context.bin",
        "evaluation.bin",
        *(name for word in word_names for name in word),
    }
    if {p.name for p in folder.iterdir()} != inputs or any(
        p.is_symlink() or not p.is_file() for p in folder.iterdir()
    ):
        raise ValueError("Unexpected public affine archive contents")
    fhe = backend(PIN)
    mark(folder, "restore-public-affine")
    cc = restore(fhe, folder / "context.bin", fhe.DeserializeBinFHECryptoContext)
    cc.BTKeyLoad(restore(fhe, folder / "evaluation.bin", fhe.DeserializeBinFHEBTKey))
    words = [
        [restore(fhe, folder / name, fhe.DeserializeLWECiphertext) for name in word]
        for word in word_names
    ]
    arithmetic = Arithmetic(
        lambda name, a, b: cc.EvalBinGate(getattr(fhe, name), a, b), cc.EvalNOT
    )
    mark(folder, "public-query-lane-0")
    now = monotonic()
    answer = arithmetic.affine_lane(
        words, weights, bias, accumulator_width, model["fractional"]
    )
    seconds = monotonic() - now
    constants = {}
    for i, value in enumerate(answer):
        if type(value) is int:
            constants[str(i)] = value
        else:
            write(fhe, folder / f"output-{i}.bin", value)
    print(
        json.dumps(dict(seconds=seconds, constants=constants, width=len(answer))),
        flush=True,
    )


def run():
    model, weights, bias, input_width, _ = parameters()
    fixture = next(
        row
        for row in json.loads(FIXTURES.read_text())
        if row["id"] == "manifests/eos/0"
    )
    row = embeddings(model, fixture["context"])[-1]
    expected = rounded(dot(row, weights), 1 << model["fractional"]) + bias
    fhe = backend(PIN)
    started = monotonic()
    TARGET.mkdir(parents=True, exist_ok=True)
    report = dict(security="STD128", fixture=fixture["id"])
    try:
        with tempfile.TemporaryDirectory(prefix="aevyx-stage74-affine-") as temp:
            folder = Path(temp)
            cc = fhe.BinFHEContext()
            cc.GenerateBinFHEContext(fhe.STD128)
            secret = cc.KeyGen()
            cc.BTKeyGen(secret)
            write(fhe, folder / "context.bin", cc)
            write(fhe, folder / "evaluation.bin", cc.GetBTKey())
            for value, word in zip(row, names(input_width), strict=True):
                for bit, name in zip(bits(value, input_width), word, strict=True):
                    write(fhe, folder / name, cc.Encrypt(secret, bit))
            report["evaluation_key_bytes"] = (folder / "evaluation.bin").stat().st_size
            report["public_input_bytes"] = sum(
                p.stat().st_size for p in folder.iterdir()
            )
            del cc
            command = [
                sys.executable,
                "-m",
                "experiments.crypto.integer_affine_feasibility",
                "--worker",
                temp,
            ]
            payload, resources = invoke(
                "stage74-affine",
                folder,
                command=command,
                telemetry=TARGET / "status.json",
            )
            output = json.loads(payload)
            report["evaluator"] = resources
            report["evaluation_seconds"] = output["seconds"]
            verify = fhe.BinFHEContext()
            verify.GenerateBinFHEContext(fhe.STD128)
            result = []
            for i in range(output["width"]):
                if str(i) in output["constants"]:
                    result.append(output["constants"][str(i)])
                else:
                    ct = restore(
                        fhe, folder / f"output-{i}.bin", fhe.DeserializeLWECiphertext
                    )
                    result.append(verify.Decrypt(secret, ct, 4))
            report["return_bytes"] = sum(
                p.stat().st_size for p in folder.glob("output-*.bin")
            )
            report["exact"] = decode(result, signed=True) == expected
    except (RuntimeError, OSError, ValueError) as exc:
        report.update(exact=False, error=str(exc))
    report["seconds"] = monotonic() - started
    save(TARGET / "results.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]))
    else:
        run()
