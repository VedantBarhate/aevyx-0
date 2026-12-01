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
ROOT = Path("runs/stage_07_1/public_comparison")
CAP = 8 * 1024**3


def export(folder):
    if sys.stdout.isatty():
        raise RuntimeError("Trusted setup requires a private pipe")
    fhe, cc = context(2, 12, True, 32, 48, pin=PIN)
    keys = cc.KeyGen()
    lwe_key, lwe = switching_setup(fhe, cc, 2, False, False)
    mark(folder, "switching-keygen")
    cc.EvalSchemeSwitchingKeyGen(keys, lwe_key)

    def write(name, value):
        mark(folder, "export-" + name)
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
    mark(folder, "export-multiply")
    if not cc.SerializeEvalMultKey(str(folder / "multiply"), fhe.BINARY):
        raise RuntimeError("Cannot export multiplication keys")
    mark(folder, "export-rotate")
    if not cc.SerializeEvalAutomorphismKey(str(folder / "rotate"), fhe.BINARY):
        raise RuntimeError("Cannot export automorphism keys")
    mark(folder, "trusted-key-handoff")
    sys.stdout.buffer.write(fhe.Serialize(keys.secretKey, fhe.BINARY))


def public_inventory(folder):
    """Validate the public archive before any native deserialization."""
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
    entries = list(folder.iterdir())
    if any(path.is_symlink() or not path.is_file() for path in entries):
        raise ValueError("Invalid public archive entry")
    files = {path.name for path in entries}
    boot = sorted(
        name for name in files if name.startswith("boot-") and name[5:].isdigit()
    )
    if not boot or files != public_names | set(boot) | {"phase"}:
        raise ValueError("Unexpected public comparison material")

    return boot


def evaluate(folder):
    boot = public_inventory(folder)
    fhe = backend(PIN)

    def load(name, method):
        value, ok = method(str(folder / name), fhe.BINARY)
        if not ok:
            raise RuntimeError(f"Cannot import {name}")
        return value

    mark(folder, "restore-context")
    cc = load("context", fhe.DeserializeCryptoContext)
    mark(folder, "restore-multiply")
    if not cc.DeserializeEvalMultKey(str(folder / "multiply"), fhe.BINARY):
        raise RuntimeError("Cannot restore multiplication keys")
    mark(folder, "restore-rotate")
    if not cc.DeserializeEvalAutomorphismKey(str(folder / "rotate"), fhe.BINARY):
        raise RuntimeError("Cannot restore automorphism keys")
    left = load("left", fhe.DeserializeCiphertext)
    right = load("right", fhe.DeserializeCiphertext)
    lwe = load("binfhe", fhe.DeserializeBinFHECryptoContext)
    cc.SetBinCCForSchemeSwitch(lwe)
    cc.SetSwkFC(load("reverse", fhe.DeserializeCiphertext))
    for name in boot:
        mark(folder, "restore-" + name)
        lwe.BTKeyMapLoadSingleElement(
            int(name[5:]), load(name, fhe.DeserializeBinFHEBTKey)
        )
    modulus = (1 << 25) // (2 * lwe.GetBeta())
    cc.EvalCompareSwitchPrecompute(modulus, 512)
    print("public evaluator comparison", file=sys.stderr, flush=True)
    mark(folder, "evaluate-comparison")
    result = cc.EvalCompareSchemeSwitching(left, right, 2, 2)
    sys.stdout.buffer.write(fhe.Serialize(result, fhe.BINARY))


def mark(folder, phase):
    (folder / "phase").write_text(phase, encoding="utf-8")
    print(phase, file=sys.stderr, flush=True)


def proc_kib(path, name):
    for line in path.read_text().splitlines():
        if line.startswith(name + ":"):
            return int(line.split()[1])
    return 0


def tree_rss(pid):
    """Sum working sets for the child process and any descendants."""
    task = Path(f"/proc/{pid}/task/{pid}/children")
    try:
        children = [int(value) for value in task.read_text().split()]
        used = proc_kib(Path(f"/proc/{pid}/status"), "VmRSS") * 1024
    except FileNotFoundError:
        return 0
    return used + sum(tree_rss(child) for child in children)


def windows_available():
    """Return the Windows counter through WSL interop when accessible."""
    program = Path("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
    if not program.is_file():
        return None
    try:
        result = subprocess.run(
            [
                str(program),
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                r"[int](Get-Counter '\Memory\Available MBytes').CounterSamples[0].CookedValue",
            ],
            capture_output=True,
            timeout=4,
            check=True,
        )
        return (
            int(result.stdout.decode(errors="replace").replace(chr(0), "").strip())
            * 1024**2
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def invoke(mode, folder, *, command=None, telemetry=None):
    command = (
        command
        if command is not None
        else [
            sys.executable,
            "-m",
            __name__
            if __name__ != "__main__"
            else "experiments.crypto.openfhe_recovery",
            mode,
            str(folder),
        ]
    )
    start = monotonic()
    peak = 0
    phase_peaks = {}
    available_min = None
    swap_peak = 0
    tree_peak = 0
    host_min = None
    last_snapshot = -15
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
                        rss = (
                            proc_kib(Path(f"/proc/{process.pid}/status"), "VmRSS")
                            * 1024
                        )
                        peak = max(peak, rss)
                    except FileNotFoundError:
                        continue
                    phase = (
                        (folder / "phase").read_text()
                        if (folder / "phase").exists()
                        else "startup"
                    )
                    phase_peaks[phase] = max(phase_peaks.get(phase, 0), rss)
                    meminfo = Path("/proc/meminfo")
                    available = proc_kib(meminfo, "MemAvailable") * 1024
                    available_min = (
                        available
                        if available_min is None
                        else min(available_min, available)
                    )
                    swap_peak = max(
                        swap_peak,
                        1024
                        * (
                            proc_kib(meminfo, "SwapTotal")
                            - proc_kib(meminfo, "SwapFree")
                        ),
                    )
                    seconds = monotonic() - start
                    reason = (
                        "process RSS"
                        if peak > CAP
                        else "guest memory reserve"
                        if available < 512 * 1024**2
                        else "timeout"
                        if seconds > 600
                        else None
                    )
                    if telemetry is not None:
                        tree_peak = max(tree_peak, rss, tree_rss(process.pid))
                        if seconds - last_snapshot >= 15:
                            host_available = windows_available()
                            if host_available is not None:
                                host_min = (
                                    host_available
                                    if host_min is None
                                    else min(host_min, host_available)
                                )
                            last_snapshot = seconds
                        if host_min is not None and host_min < 384 * 1024**2:
                            reason = reason or "host memory reserve"
                        if tree_peak > CAP:
                            reason = reason or "process-tree RSS"
                        telemetry.write_text(
                            json.dumps(
                                dict(
                                    active_phase=phase,
                                    elapsed_seconds=seconds,
                                    child_peak_bytes=peak,
                                    tree_peak_bytes=tree_peak,
                                    guest_min_bytes=available_min,
                                    host_min_bytes=host_min,
                                    swap_peak_bytes=swap_peak,
                                    temporary_bytes=sum(
                                        p.stat().st_size for p in folder.iterdir()
                                    ),
                                    stop_reason=reason,
                                    phase_peaks=phase_peaks,
                                ),
                                indent=2,
                            )
                            + "\n",
                            encoding="utf-8",
                        )
                    if reason:
                        files = {
                            p.name: p.stat().st_size
                            for p in folder.iterdir()
                            if p.name != "phase"
                        }
                        raise RuntimeError(
                            f"{mode} stopped on {reason} at {phase} after {seconds:.2f} s; RSS {peak}; guest available {available}; "
                            f"phase RSS {phase_peaks}; public bytes {files}"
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
            "phase_peak_bytes": phase_peaks,
            "guest_available_min_bytes": available_min,
            "swap_peak_bytes": swap_peak,
        }


def precision(folder):
    """Probe strict ordering and exact equality using the verified compact CKKS context."""
    from math import isfinite

    mark(folder, "precision-context")
    slots = 8
    fhe, cc = context(slots, 13, True, 35, 50)
    keys = cc.KeyGen()
    lwe_key, lwe = switching_setup(fhe, cc, slots, False, False)
    mark(folder, "precision-keygen")
    cc.EvalSchemeSwitchingKeyGen(keys, lwe_key)
    modulus = (1 << 25) // (2 * lwe.GetBeta())
    root = ROOT.parent / "comparison_precision"
    root.mkdir(parents=True, exist_ok=True)
    target = root / "native.json"
    report = dict(
        ring=cc.GetRingDimension(),
        lwe_dimension=lwe.Getn(),
        modulus=modulus,
        offsets=[-50, 0, 50],
        batches=[],
    )
    probes = [
        sign * margin
        for margin in (10, 1, 0.1, 0.01, 0.00423639, 0.001, 0.0001, 0)
        for sign in (-1, 1)
    ]
    for scale in (512, 1024):
        cc.EvalCompareSwitchPrecompute(modulus, scale)
        for index in range(0, len(probes), slots):
            values = probes[index : index + slots]
            right = [(-50.0, 0.0, 50.0)[(j + index) % 3] for j in range(slots)]
            left = [a + b for a, b in zip(values, right)]
            mark(folder, f"precision-{scale}-{index // slots}")
            started = monotonic()
            inputs = [
                cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext(xs))
                for xs in (left, right)
            ]
            ciphertext = cc.EvalCompareSchemeSwitching(*inputs, slots, slots)
            actual = decrypt(cc, keys.secretKey, ciphertext, slots)
            rows = []
            for d, offset, y in zip(values, right, actual):
                expected = int(d < 0) if d else None
                rows.append(
                    dict(
                        delta=d,
                        offset=offset,
                        indicator=y if isfinite(y) else None,
                        expected=expected,
                        correct=(y > 0.5) == bool(expected)
                        if expected is not None and isfinite(y)
                        else None,
                        error=abs(y - expected)
                        if expected is not None and isfinite(y)
                        else None,
                    )
                )
            report["batches"].append(
                dict(scale=scale, seconds=monotonic() - started, rows=rows)
            )
            target.write_text(
                json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
            )


def sharpen(folder, reserve=False):
    """Revisit the observed eight-way indicator error with the existing cubic circuit."""
    from experiments.crypto.stage7 import run

    mark(folder, "eight-slot-recovery")
    report = {"reserve_trial": reserve}
    start = monotonic()
    try:
        report["passed"] = run(
            "argmax",
            8,
            False,
            report,
            True,
            sharpen=True,
            ckks_override=(18, 35, 48, 5) if reserve else None,
            ring_limit=32768 if reserve else None,
            progress=lambda phase: mark(folder, phase),
        )
    except (RuntimeError, OSError, AttributeError, ValueError) as exc:
        report.update(passed=False, error=str(exc))
    report["wall_seconds"] = monotonic() - start
    filename = "eight-sharpened-reserve.json" if reserve else "eight-sharpened.json"
    target = ROOT.parent / "native_argmax" / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def vocabulary(folder):
    """Try one selected secure 32-slot profile on the frozen natural EOS fixture."""
    from experiments.crypto.stage7 import run

    mark(folder, "vocabulary-context-and-selection")
    report = {
        "package": PIN,
        "ckks_security": "HEStd_128_classic",
        "fhew_security": "STD128",
        "fixture": "manifests/eos/0",
    }
    start = monotonic()
    try:
        report["passed"] = run(
            "argmax",
            32,
            False,
            report,
            True,
            fixture=report["fixture"],
            sharpen=True,
            ckks_override=(19, 34, 48, 5),
            pin=PIN,
            ring_limit=32768,
            progress=lambda phase: mark(folder, phase),
        )
    except (RuntimeError, OSError, AttributeError, ValueError) as exc:
        report.update(passed=False, error=str(exc))
    report["wall_seconds"] = monotonic() - start
    target = ROOT.parent / "natural_fixtures" / "eos-32.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def main():
    if len(sys.argv) == 3:
        mode, directory = sys.argv[1:]
        {
            "export": export,
            "evaluate": evaluate,
            "precision": precision,
            "sharpen": sharpen,
            "sharpen-reserve": lambda path: sharpen(path, reserve=True),
            "vocabulary": vocabulary,
        }[mode](Path(directory))
        return
    if sys.argv[1:] in (
        ["--precision"],
        ["--sharpen"],
        ["--sharpen-reserve"],
        ["--vocabulary"],
    ):
        experiment = sys.argv[1][2:]
        location = (
            ROOT.parent
            / {
                "precision": "comparison_precision",
                "sharpen": "native_argmax",
                "sharpen-reserve": "native_argmax",
                "vocabulary": "natural_fixtures",
            }[experiment]
        )
        location.mkdir(parents=True, exist_ok=True)
        report = {}
        try:
            with tempfile.TemporaryDirectory(prefix="aevyx-precision-") as path:
                _, report = invoke(experiment, Path(path))
            report["completed"] = True
            data_file = {
                "sharpen": "eight-sharpened.json",
                "sharpen-reserve": "eight-sharpened-reserve.json",
                "vocabulary": "eos-32.json",
            }.get(experiment)
            report["passed"] = (
                data_file is None
                or json.loads((location / data_file).read_text(encoding="utf-8"))[
                    "passed"
                ]
            )
        except (RuntimeError, OSError) as exc:
            report.update(passed=False, error=str(exc))
        resource_name = (
            "resources-reserve.json"
            if experiment == "sharpen-reserve"
            else "resources.json"
        )
        (location / resource_name).write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(report, indent=2))
        raise SystemExit(0 if report["passed"] else 1)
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
            report["returned_ciphertext_bytes"] = len(ciphertext)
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
    except (
        AttributeError,
        ImportError,
        RuntimeError,
        OSError,
        TypeError,
        ValueError,
    ) as exc:
        report.update(passed=False, error=f"{type(exc).__name__}: {exc}")
    report["wall_seconds"] = monotonic() - start
    (ROOT / "comparison-stream.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
