"""Run one public OpenFHE lab gate with a memory limit and bounded runtime."""

import argparse
import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from time import monotonic

import psutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("ckks", "switch", "comparison", "argmax", "bootstrap")
    )
    parser.add_argument("--slots", type=int, choices=(2, 4, 8, 16, 32), default=2)
    parser.add_argument("--alternate", action="store_true")
    parser.add_argument("--compact", action="store_true")
    parser.add_argument(
        "--fixture", help="one public manifest fixture for 32-slot argmax"
    )
    parser.add_argument("--seconds", type=int, default=600)
    parser.add_argument("--sharpen", action="store_true")
    args = parser.parse_args()
    if args.fixture and (args.mode != "argmax" or args.slots != 32):
        parser.error("--fixture requires argmax --slots 32")
    command = [
        sys.executable,
        "-m",
        "experiments.crypto.stage7",
        args.mode,
        "--slots",
        str(args.slots),
    ]
    if args.alternate:
        command.append("--alternate")
    if args.compact:
        command.append("--compact")
    if args.fixture:
        command.extend(["--fixture", args.fixture])
    if args.sharpen:
        command.append("--sharpen")
    folder = Path("runs/stage_07/resources")
    folder.mkdir(parents=True, exist_ok=True)
    suffix = ("-alt" if args.alternate else "") + ("-compact" if args.compact else "")
    if args.fixture:
        suffix += "-fixture-" + sha256(args.fixture.encode()).hexdigest()[:12]
    if args.sharpen:
        suffix += "-sharp"
    name = f"{args.mode}-{args.slots}{suffix}"
    start = monotonic()
    peak = 0
    reason = None
    reserve = 512 * 1024**2
    limit = min(8 * 1024**3, psutil.virtual_memory().total - reserve)
    min_available = psutil.virtual_memory().available
    peak_swap = psutil.swap_memory().used
    with (folder / f"{name}.log").open("w", encoding="utf-8") as log:
        env = dict(os.environ, OMP_NUM_THREADS="2")
        with subprocess.Popen(
            command, stdout=log, stderr=subprocess.STDOUT, env=env
        ) as worker:
            sampler = psutil.Process(worker.pid)
            try:
                while worker.poll() is None:
                    try:
                        peak = max(peak, sampler.memory_info().rss)
                    except psutil.NoSuchProcess:
                        break
                    available = psutil.virtual_memory().available
                    min_available = min(min_available, available)
                    peak_swap = max(peak_swap, psutil.swap_memory().used)
                    if peak > limit or available < reserve:
                        reason = "resident-memory limit"
                    elif monotonic() - start > args.seconds:
                        reason = "timeout"
                    if reason:
                        worker.kill()
                        break
                    try:
                        worker.wait(timeout=0.2)
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if worker.poll() is None:
                    worker.kill()
                status = worker.wait()
    result = dict(
        command=command[1:],
        peak_bytes=peak,
        memory_limit_bytes=limit,
        min_guest_available_bytes=min_available,
        peak_guest_swap_bytes=peak_swap,
        wall_seconds=monotonic() - start,
        timeout_seconds=args.seconds,
        stop_reason=reason,
        exit_code=status,
    )
    target = folder / f"{name}.json"
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if status else 0)


if __name__ == "__main__":
    main()
