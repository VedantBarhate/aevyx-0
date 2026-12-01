"""Compare two encrypted values in a fresh OpenFHE 1.6 evaluator process."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic

from aevyx.crypto.openfhe_backend.context import (
    backend,
    context,
    decrypt,
    switching_setup,
)

PIN = "1.6.1.0.24.4"
ROOT = Path("runs/stage_07/public_roundtrip")
CAP = 8 * 1024**3


def export(folder):
    if sys.stdout.isatty():
        raise RuntimeError("Trusted setup requires a private pipe")
    fhe, cc = context(2, 13, True, 35, 50, pin=PIN)
    keys = cc.KeyGen()
    lwe_key, lwe = switching_setup(fhe, cc, 2, False, False)
    print("switching key generation", file=sys.stderr, flush=True)
    cc.EvalSchemeSwitchingKeyGen(keys, lwe_key)

    def write(name, value):
        if not fhe.SerializeToFile(str(folder / name), value, fhe.BINARY):
            raise RuntimeError(f"Cannot export {name}")

    for name, value in (
        ("context", cc),
        ("public", keys.publicKey),
        ("binfhe", lwe),
        ("reverse", cc.GetSwkFC()),
        ("left", cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext([-3.0, 7.0]))),
        ("right", cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext([0.0, 0.0]))),
    ):
        write(name, value)
    for base, value in lwe.GetBTKeyMap().items():
        write(f"boot-{int(base)}", value)
    (folder / "multiply").write_bytes(fhe.SerializeEvalMultKeyString(fhe.BINARY))
    (folder / "rotate").write_bytes(fhe.SerializeEvalAutomorphismKeyString(fhe.BINARY))
    sys.stdout.buffer.write(fhe.Serialize(keys.secretKey, fhe.BINARY))


def evaluate(folder):
    fhe = backend(PIN)
    public_names = {
        "context",
        "public",
        "binfhe",
        "reverse",
        "left",
        "right",
        "multiply",
        "rotate",
    }
    files = {path.name for path in folder.iterdir()}
    boot = sorted(
        name for name in files if name.startswith("boot-") and name[5:].isdigit()
    )
    if not boot or files != public_names | set(boot):
        raise ValueError("Unexpected public comparison material")

    def load(name, method):
        value, ok = method(str(folder / name), fhe.BINARY)
        if not ok:
            raise RuntimeError(f"Cannot import {name}")
        return value

    cc = load("context", fhe.DeserializeCryptoContext)
    fhe.DeserializeEvalMultKeyString((folder / "multiply").read_bytes(), fhe.BINARY)
    fhe.DeserializeEvalAutomorphismKeyString(
        (folder / "rotate").read_bytes(), fhe.BINARY
    )
    left = load("left", fhe.DeserializeCiphertext)
    right = load("right", fhe.DeserializeCiphertext)
    lwe = load("binfhe", fhe.DeserializeBinFHECryptoContext)
    cc.SetBinCCForSchemeSwitch(lwe)
    cc.SetSwkFC(load("reverse", fhe.DeserializeCiphertext))
    for name in boot:
        lwe.BTKeyMapLoadSingleElement(
            int(name[5:]), load(name, fhe.DeserializeBinFHEBTKey)
        )
    modulus = (1 << 25) // (2 * lwe.GetBeta())
    cc.EvalCompareSwitchPrecompute(modulus, 512)
    print("public evaluator comparison", file=sys.stderr, flush=True)
    result = cc.EvalCompareSchemeSwitching(left, right, 2, 2)
    sys.stdout.buffer.write(fhe.Serialize(result, fhe.BINARY))


def proc_kib(path, name):
    for line in path.read_text().splitlines():
        if line.startswith(name + ":"):
            return int(line.split()[1])
    return 0


def invoke(mode, folder):
    command = [
        sys.executable,
        "-m",
        __name__
        if __name__ != "__main__"
        else "experiments.crypto.openfhe_public_compare",
        mode,
        str(folder),
    ]
    start = monotonic()
    peak = 0
    with subprocess.Popen(
        command, stdout=subprocess.PIPE, env=dict(os.environ, OMP_NUM_THREADS="2")
    ) as process:
        try:
            while True:
                try:
                    payload, _ = process.communicate(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    try:
                        peak = max(
                            peak,
                            proc_kib(Path(f"/proc/{process.pid}/status"), "VmRSS")
                            * 1024,
                        )
                    except FileNotFoundError:
                        continue
                    if (
                        peak > CAP
                        or proc_kib(Path("/proc/meminfo"), "MemAvailable") * 1024
                        < 512 * 1024**2
                        or monotonic() - start > 600
                    ):
                        raise RuntimeError(
                            f"{mode} crossed resource guard at RSS {peak} bytes"
                        )
                    if sum(p.stat().st_size for p in folder.iterdir()) > CAP:
                        raise RuntimeError(
                            "Public material exceeded the 8 GiB scratch budget"
                        )
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if process.returncode:
            raise RuntimeError(f"{mode} exited {process.returncode}")
        return payload, {
            "pid": process.pid,
            "seconds": monotonic() - start,
            "peak_bytes": peak,
        }


def main():
    if len(sys.argv) == 3:
        mode, directory = sys.argv[1:]
        {"export": export, "evaluate": evaluate}[mode](Path(directory))
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    start = monotonic()
    report = {"package": PIN}
    try:
        if shutil.disk_usage(tempfile.gettempdir()).free < 9 * 1024**3:
            raise RuntimeError(
                "Less than 9 GiB available for temporary public evaluation material"
            )
        with tempfile.TemporaryDirectory(prefix="aevyx-openfhe-") as path:
            folder = Path(path)
            secret, report["export"] = invoke("export", folder)
            report["public_files"] = {
                p.name: p.stat().st_size for p in folder.iterdir()
            }
            # The evaluator is a fresh process. Only the public folder path is an input.
            ciphertext, report["evaluate"] = invoke("evaluate", folder)
            fhe = backend(PIN)
            cc, ok = fhe.DeserializeCryptoContext(str(folder / "context"), fhe.BINARY)
            if not ok:
                raise RuntimeError("Cannot restore client comparison context")
            key = fhe.DeserializePrivateKeyString(secret, fhe.BINARY)
            output = fhe.DeserializeCiphertextString(ciphertext, fhe.BINARY)
            report["decoded"] = decrypt(cc, key, output, 2)
            report["passed"] = (
                max(abs(x - y) for x, y in zip(report["decoded"], [1, 0])) < 0.01
            )
    except (AttributeError, ImportError, RuntimeError, OSError, TypeError) as exc:
        report.update(passed=False, error=f"{type(exc).__name__}: {exc}")
    report["wall_seconds"] = monotonic() - start
    (ROOT / "comparison.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
