"""Stage 7.6 trusted orchestration and separately supervised evaluator."""

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
from time import monotonic, sleep

from aevyx.crypto.integer_backend.model import embeddings, forward
from aevyx.crypto.integer_selection import ELIGIBLE
from aevyx.tokenizer import CharacterTokenizer
from benchmarks.radix_transformer import counts
from experiments.crypto.integer_width_analysis import bounds, digest, save
from experiments.crypto.openfhe_recovery import proc_kib, tree_rss, windows_available
from experiments.crypto.stage74 import load
from experiments.crypto.stage75 import FIXTURES, ROOT as STAGE75, verify_preservation

ROOT = Path("runs/stage_07_6")
MODEL = Path("runs/stage_07_4/model.json")
WIDTHS = MODEL.with_name("bounds.json")
MODEL_HASH = "e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94"
BINARY = ROOT / "evaluator"
MIB = 1024**2
CAP = 8192 * MIB


def preserve():
    previous = json.loads((STAGE75 / "stage74_preservation.json").read_text())
    if len(previous) != 14 or any(
        digest(name) != value for name, value in previous.items()
    ):
        raise ValueError("Stage 7.4 preservation mismatch")
    model = load()
    if digest(MODEL) != MODEL_HASH:
        raise ValueError("Frozen Q16 archive mismatch")
    widths = json.loads(WIDTHS.read_text())
    expected = {str(n): row for n, row in bounds(model).items()}
    if widths != expected or any(
        max(
            row["embedding"]["signed_width"],
            row["o"]["signed_width"],
            row["attention_residual"]["signed_width"],
        )
        > 32
        or any(stage["signed_width"] > 64 for stage in row.values())
        for row in widths.values()
    ):
        raise ValueError("Conservative width manifest mismatch")
    preserved = verify_preservation() + len(previous)
    save(
        ROOT / "preservation.json",
        {
            "artifact_fingerprints": preserved,
            "model_sha256": MODEL_HASH,
            "bounds_sha256": digest(WIDTHS),
            "contexts": len(widths),
        },
    )
    return model


def winner(logits):
    return max(ELIGIBLE, key=lambda index: (logits[index], -index))


def frozen_cases():
    rows = [
        row for row in json.loads(FIXTURES.read_text()) if row["group"] == "natural"
    ]
    result = {}
    for name, length in (("short", 1), ("full", 16)):
        row = next(row for row in rows if len(row["context"]) == length)
        result[name] = row
    return result


def reference_case(model, fixture=None, prompt=None):
    if fixture is None:
        from aevyx.crypto.weights import embeddings as float_embeddings
        from aevyx.crypto.weights import load_bundle, reference

        context = CharacterTokenizer().encode(prompt, add_bos=True)[-16:]
        floats = reference(
            float_embeddings(prompt, load_bundle("client")), load_bundle("original")
        ).tolist()
    else:
        context, floats = fixture["context"], fixture["logits"]
    inputs = embeddings(model, context)
    logits = forward(model, inputs)
    return {
        "embeddings": inputs,
        "logits": logits,
        "floats": floats,
        "token": winner(logits),
        "float_token": winner(floats),
    }


def budget(context, seconds, approved):
    maximum = 7200 if context < 16 else 28800
    if not 0 < seconds <= maximum:
        raise ValueError(f"Timeout must be between 1 and {maximum} seconds")
    if seconds > 600 and not approved:
        raise PermissionError("Extended native timeout requires explicit approval")


def role(binary, *arguments, timeout=300):
    output = subprocess.run(
        [str(binary), *map(str, arguments)],
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return json.loads(output.stdout)


def latest_event(directory):
    path = directory / "operations.jsonl"
    if path.exists():
        for line in reversed(path.read_text().splitlines()):
            try:
                return json.loads(line)
            except ValueError:
                continue
    return {"phase": "restore"}


def guard_reason(elapsed, timeout, rss, guest, host, scratch, free_disk):
    if elapsed >= timeout:
        return "approved timeout"
    if rss >= CAP:
        return "8 GiB process tree limit"
    if guest < 512 * MIB:
        return "guest memory reserve"
    if host is not None and host < 384 * MIB:
        return "host memory reserve"
    if scratch > CAP or free_disk < 512 * MIB:
        return "scratch disk guard"
    return None


def process_cpu_seconds(pid, ticks_per_second):
    try:
        children = Path(f"/proc/{pid}/task/{pid}/children").read_text().split()
    except FileNotFoundError:
        return 0.0
    ticks = 0
    for process in (pid, *children):
        try:
            stats = Path(f"/proc/{process}/stat").read_text().rsplit(") ", 1)[1].split()
            ticks += int(stats[11]) + int(stats[12])
        except FileNotFoundError:
            continue
    return ticks / ticks_per_second


def supervise(command, public, output, timeout, threads):
    stdout, stderr = output / "worker.stdout", output / "worker.stderr"
    start = monotonic()
    peak = swap_peak = 0
    minimum_guest = minimum_host = host = None
    next_host = start
    telemetry = {}
    ticks_per_second = os.sysconf("SC_CLK_TCK")
    with stdout.open("w") as out, stderr.open("w") as err:
        process = subprocess.Popen(
            ["timeout", "--foreground", "--signal=KILL", f"{timeout}s", *command],
            stdout=out,
            stderr=err,
            start_new_session=True,
            env={
                "PATH": "/usr/bin:/bin",
                "LC_ALL": "C",
                "RAYON_NUM_THREADS": str(threads),
            },
        )
        try:
            while process.poll() is None:
                now = monotonic()
                if now >= next_host:
                    host = windows_available()
                    if host is not None:
                        minimum_host = (
                            host if minimum_host is None else min(host, minimum_host)
                        )
                    next_host = now + 30
                elapsed = now - start
                rss = tree_rss(process.pid)
                peak = max(peak, rss)
                meminfo = Path("/proc/meminfo")
                guest = proc_kib(meminfo, "MemAvailable") * 1024
                minimum_guest = (
                    guest if minimum_guest is None else min(guest, minimum_guest)
                )
                swap = (
                    proc_kib(meminfo, "SwapTotal") - proc_kib(meminfo, "SwapFree")
                ) * 1024
                swap_peak = max(swap_peak, swap)
                scratch = sum(
                    path.stat().st_size
                    for directory in (public, output)
                    for path in directory.iterdir()
                    if path.is_file()
                )
                cpu_seconds = process_cpu_seconds(process.pid, ticks_per_second)
                reason = guard_reason(
                    elapsed,
                    timeout,
                    rss,
                    guest,
                    host,
                    scratch,
                    shutil.disk_usage(output).free,
                )
                telemetry = dict(
                    latest_event(output),
                    elapsed_seconds=elapsed,
                    peak_rss_bytes=peak,
                    guest_min_bytes=minimum_guest,
                    host_min_bytes=minimum_host,
                    scratch_bytes=scratch,
                    swap_peak_bytes=swap_peak,
                    stop_reason=reason,
                    worker_cpu_seconds=cpu_seconds,
                )
                save(output / ".resources.tmp", telemetry)
                (output / ".resources.tmp").replace(output / "resources.json")
                if reason:
                    raise RuntimeError(reason)
                sleep(3)
        except KeyboardInterrupt:
            save(output / "resources.json", dict(telemetry, stop_reason="cancelled"))
            raise
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    if process.returncode:
        if process.returncode in (-9, 124, 137) and monotonic() - start >= timeout - 1:
            save(
                output / "resources.json",
                dict(telemetry, stop_reason="approved timeout"),
            )
            raise RuntimeError("approved timeout")
        raise RuntimeError(f"Evaluator exited {process.returncode}. See {stderr}.")
    return json.loads(stdout.read_text()), telemetry


def execute(args):
    binary = args.binary.resolve(strict=True)
    model = preserve()
    manifest = frozen_cases()
    save(
        ROOT / "frozen_cases.json",
        {
            name: {
                "id": row["id"],
                "context": len(row["context"]),
                "integer_token": reference_case(model, row)["token"],
                "float_token": row["expected"],
            }
            for name, row in manifest.items()
        },
    )
    fixture = reference_case(model, manifest.get(args.case), args.prompt or "the cat")
    context = len(fixture["embeddings"])
    budget(context, args.timeout, args.approved_extended)
    label = getattr(args, "run_label", None)
    if label and (not label.isascii() or not label.replace("-", "").isalnum()):
        raise ValueError("Run label must contain only ASCII letters, digits and hyphens")
    run_name = "prediction-" + args.case + ("-" + label if label else "")
    output = (ROOT / run_name).resolve()
    output.mkdir(exist_ok=False)
    save(
        output / "planned_operations.json",
        dict(
            counts(context),
            bridge_muxes=248,
            one_hot_comparisons=32,
            positioned_coordinate_adds=8,
            reuse_affine_lanes=1,
        ),
    )
    start = monotonic()

    def remaining():
        seconds = args.timeout - math.ceil(monotonic() - start)
        if seconds <= 0:
            raise RuntimeError("approved timeout")
        return min(300, seconds)

    with tempfile.TemporaryDirectory(prefix="aevyx-stage76-") as temp:
        private = Path(temp) / "private"
        public = Path(temp) / "public"
        private.mkdir(mode=0o700)
        public.mkdir(mode=0o700)
        shutil.copyfile(MODEL, public / "model.json")
        if digest(public / "model.json") != MODEL_HASH:
            raise ValueError("Copied model identity mismatch")
        config = {
            "context": context,
            "archive_sha256": MODEL_HASH,
            "profile": args.profile,
        }
        save(private / "fixture.json", fixture)
        save(public / "config.json", config)
        setup = role(binary, "setup", public, private, timeout=remaining())
        public_bytes = sum(path.stat().st_size for path in public.iterdir())
        save(
            output / "session.json",
            dict(
                config,
                threads=args.threads,
                timeout=args.timeout,
                server_sha256=digest(public / "server.bin"),
                binary_sha256=digest(binary),
            ),
        )
        try:
            evaluation, resources = supervise(
                [str(binary), "evaluate", str(public), str(output)],
                public,
                output,
                args.timeout - math.ceil(monotonic() - start),
                args.threads,
            )
        except (RuntimeError, KeyboardInterrupt) as exc:
            checkpoints = sorted(output.glob("checkpoint-*.complete"))
            saved = {}
            for item in checkpoints:
                for payload in output.glob(item.stem + "-*.bin"):
                    saved[payload.name] = digest(payload)
            save(
                output / "partial.json",
                {
                    "context": context,
                    "profile": args.profile,
                    "ciphertext_representation": "TFHE-rs FheInt64",
                    "reason": str(exc) if str(exc) else "cancelled",
                    "latest_event": latest_event(output),
                    "total_orchestration_seconds": monotonic() - start,
                    "completed_encrypted_checkpoints": [
                        item.stem for item in checkpoints
                    ],
                    "checkpoint_sha256": saved,
                    "integrated_exact": False,
                    "stopped_without_intermediate_decryption": True,
                },
            )
            raise
        checked = role(binary, "verify", public, private, output, timeout=remaining())
        diagnostics = role(
            binary, "diagnostics", public, private, output, timeout=remaining()
        )
        public_key_bytes = (public / "server.bin").stat().st_size
    report = dict(
        context=context,
        public_only=True,
        setup=setup,
        evaluation=evaluation,
        verification=checked,
        diagnostics=diagnostics,
        resources=resources,
        public_input_bytes=public_bytes,
        server_key_bytes=public_key_bytes,
        total_seconds=monotonic() - start,
        integrated_exact=checked["exact"] and diagnostics["exact"],
    )
    save(output / "result.json", report)
    if not report["integrated_exact"]:
        raise ValueError(
            "Trusted verification did not match the independent Q16 reference"
        )
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=("short", "full", "prompt"), default="short")
    parser.add_argument("--prompt")
    parser.add_argument("--binary", type=Path, default=BINARY)
    parser.add_argument(
        "--profile", choices=("sequential", "batched", "mixed"), default="mixed"
    )
    parser.add_argument("--threads", type=int, choices=(4, 8), default=8)
    parser.add_argument("--run-label", help="Suffix for a new evidence directory")
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--approved-extended", action="store_true")
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        model = preserve()
        save(
            ROOT / "frozen_cases.json",
            {
                name: {
                    "id": row["id"],
                    "context": len(row["context"]),
                    "integer_token": reference_case(model, row)["token"],
                    "float_token": row["expected"],
                }
                for name, row in frozen_cases().items()
            },
        )
    else:
        execute(args)


if __name__ == "__main__":
    main()
