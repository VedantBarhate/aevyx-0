"""Public-only BinFHE tournament for one trusted fixed-point policy fixture."""

import json
import sys
import tempfile
from pathlib import Path
from time import monotonic

from aevyx.crypto.integer_selection import ELIGIBLE, bits, decode, quantize, tournament
from aevyx.crypto.openfhe_backend.context import backend
from experiments.crypto.openfhe_recovery import invoke, mark
from experiments.crypto.stage73 import PIN, ROOT, save

TARGET = ROOT / "public_discrete"
WIDTH = 32


def filenames():
    return {
        f"score-{i}-{j}.bin" for i in range(len(ELIGIBLE)) for j in range(WIDTH)
    } | {f"id-{i}-{j}.bin" for i in range(len(ELIGIBLE)) for j in range(5)}


def write(fhe, file, value):
    if not fhe.SerializeToFile(str(file), value, fhe.BINARY):
        raise RuntimeError(f"Could not serialize {file.name}")


def load(fhe, file, method):
    value, ok = method(str(file), fhe.BINARY)
    if not ok:
        raise RuntimeError(f"Could not restore {file.name}")
    return value


def validate_archive(folder):
    allowed = filenames() | {"context.bin", "boot.bin", "zero.bin"}
    actual = {p.name for p in folder.iterdir()}
    if actual != allowed or any(
        not p.is_file() or p.is_symlink() for p in folder.iterdir()
    ):
        raise ValueError("Unexpected public integer archive entries")


def worker(folder):
    validate_archive(folder)
    fhe = backend(PIN)
    mark(folder, "restore-public-context")
    cc = load(fhe, folder / "context.bin", fhe.DeserializeBinFHECryptoContext)
    mark(folder, "restore-public-key")
    cc.BTKeyLoad(load(fhe, folder / "boot.bin", fhe.DeserializeBinFHEBTKey))

    def read(name):
        return load(fhe, folder / name, fhe.DeserializeLWECiphertext)

    entries = [
        (
            [read(f"score-{i}-{j}.bin") for j in range(WIDTH)],
            [read(f"id-{i}-{j}.bin") for j in range(5)],
        )
        for i in range(len(ELIGIBLE))
    ]
    zero = read("zero.bin")

    def gate(name, a, b):
        return cc.EvalBinGate(getattr(fhe, name), a, b)

    mark(folder, "public-integer-tournament")
    started = monotonic()
    score, identity = tournament(entries, gate, cc.EvalNOT, zero)
    mark(folder, "public-integer-one-hot")
    negative = [cc.EvalNOT(bit) for bit in identity]
    one_hot = []
    for token in range(32):
        factors = [
            identity[i] if value else negative[i]
            for i, value in enumerate(bits(token, 5))
        ]
        equal = factors[0]
        for factor in factors[1:]:
            equal = gate("AND", equal, factor)
        one_hot.append(equal)
    for i, ct in enumerate(score + identity + one_hot):
        write(fhe, folder / f"result-{i}.bin", ct)
    print(json.dumps(dict(evaluation_seconds=monotonic() - started)), flush=True)


def run():
    fhe = backend(PIN)
    started = monotonic()
    report = dict(
        package=PIN,
        security="STD128",
        fractional=16,
        width=WIDTH,
        candidates=len(ELIGIBLE),
    )
    try:
        with tempfile.TemporaryDirectory(prefix="aevyx-public-discrete-") as directory:
            folder = Path(directory)
            cc = fhe.BinFHEContext()
            cc.GenerateBinFHEContext(fhe.STD128)
            secret = cc.KeyGen()
            cc.BTKeyGen(secret)
            write(fhe, folder / "context.bin", cc)
            write(fhe, folder / "boot.bin", cc.GetBTKey())
            manifest = json.loads(
                Path("runs/stage_07/manifests/logits.json").read_text()
            )
            fixture = next(r for r in manifest if r["id"] == "bos-highest-eos")
            scores = [quantize(fixture["logits"][i], WIDTH, 16) for i in ELIGIBLE]
            expected = max(zip(ELIGIBLE, scores), key=lambda x: (x[1], -x[0]))
            for i, (score, token) in enumerate(zip(scores, ELIGIBLE)):
                for label, word in (
                    ("score", bits(score, WIDTH)),
                    ("id", bits(token, 5)),
                ):
                    for j, bit in enumerate(word):
                        write(
                            fhe,
                            folder / f"{label}-{i}-{j}.bin",
                            cc.Encrypt(secret, bit),
                        )
            write(fhe, folder / "zero.bin", cc.Encrypt(secret, 0))
            del cc
            report.update(
                fixture=fixture["id"],
                float64=fixture["expected"],
                expected=expected,
                public_bytes=sum(p.stat().st_size for p in folder.iterdir()),
                evaluation_key_bytes=(folder / "boot.bin").stat().st_size,
                setup_seconds=monotonic() - started,
            )
            command = [
                sys.executable,
                "-m",
                "experiments.crypto.public_integer_selection",
                "--worker",
                directory,
            ]
            payload, process = invoke(
                "integer-evaluator",
                folder,
                command=command,
                telemetry=TARGET / "status.json",
            )
            report["evaluator"] = process | json.loads(payload)
            verifier = fhe.BinFHEContext()
            verifier.GenerateBinFHEContext(fhe.STD128)
            words = [
                verifier.Decrypt(
                    secret,
                    load(fhe, folder / f"result-{i}.bin", fhe.DeserializeLWECiphertext),
                )
                for i in range(WIDTH + 5 + 32)
            ]
            actual = (
                decode(words[WIDTH : WIDTH + 5]),
                decode(words[:WIDTH], signed=True),
            )
            indicator = words[WIDTH + 5 :]
            report.update(
                encrypted_indicator=indicator,
                eos=indicator[31],
                returned_bytes=sum(
                    p.stat().st_size for p in folder.glob("result-*.bin")
                ),
            )
            report.update(
                actual=actual,
                passed=actual == expected
                and indicator == [int(i == expected[0]) for i in range(32)],
            )
    except (RuntimeError, ValueError, TypeError, AttributeError, OSError) as exc:
        report.update(passed=False, error=str(exc))
    report["seconds"] = monotonic() - started
    save(TARGET / "comparison.json", report)
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]))
    else:
        TARGET.mkdir(parents=True, exist_ok=True)
        run()
