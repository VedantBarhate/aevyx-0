"""Small native Boolean fixed-point arithmetic probes."""

import json
import sys
import tempfile
from pathlib import Path
from time import monotonic

from aevyx.crypto.integer_selection import (
    add_words,
    bits,
    decode,
    multiply_unsigned,
    round_unsigned,
)
from aevyx.crypto.openfhe_backend.context import backend
from experiments.crypto.openfhe_recovery import invoke, mark
from experiments.crypto.stage73 import PIN, ROOT, save

TARGET = ROOT / "fixed_point" / "native_arithmetic"


def child(folder):
    fhe = backend(PIN)
    mark(folder, "arithmetic-keygen")
    cc = fhe.BinFHEContext()
    cc.GenerateBinFHEContext(fhe.STD128)
    secret = cc.KeyGen()
    cc.BTKeyGen(secret)
    zero = cc.Encrypt(secret, 0)
    operations = 0

    def gate(name, a, b):
        nonlocal operations
        if a is b:
            return zero if name == "XOR" else a
        operations += 1
        return cc.EvalBinGate(getattr(fhe, name), a, b)

    def encrypt(value):
        return [cc.Encrypt(secret, b) for b in bits(value, 6)]

    mark(folder, "word-addition")
    now = monotonic()
    summed = add_words(gate, encrypt(-17), encrypt(21), zero)
    add = dict(seconds=monotonic() - now, gates=operations)
    operations = 0
    mark(folder, "word-multiplication-and-rescale")
    start = monotonic()
    # Codes 21 and 8 at scale 16 give 10.5 after rescale. Ties-to-even gives 10.
    product = multiply_unsigned(gate, encrypt(21), encrypt(8), zero)
    scaled = round_unsigned(gate, product, 4, zero)
    mul = dict(seconds=monotonic() - start, gates=operations)
    mark(folder, "word-verify")
    add["actual"] = decode([cc.Decrypt(secret, b) for b in summed], signed=True)
    mul["actual"] = decode([cc.Decrypt(secret, b) for b in scaled])
    save(
        TARGET / "native.json",
        dict(
            security="STD128",
            signed_add=add,
            unsigned_fractional_product=mul,
            passed=add["actual"] == 4 and mul["actual"] == 10,
        ),
    )


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        child(Path(sys.argv[2]))
        return
    TARGET.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="aevyx-arithmetic-") as temp:
            cmd = [
                sys.executable,
                "-m",
                "experiments.crypto.integer_arithmetic_probe",
                "--child",
                temp,
            ]
            _, process = invoke(
                "integer-arithmetic",
                Path(temp),
                command=cmd,
                telemetry=TARGET / "status.json",
            )
        process["completed"] = True
    except (RuntimeError, OSError) as exc:
        process = dict(completed=False, error=str(exc))
    save(TARGET / "resources.json", process)
    print(json.dumps(process, indent=2))


if __name__ == "__main__":
    main()
