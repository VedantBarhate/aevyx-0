"""Run the Stage 8 native role behind the existing resource supervisor."""

import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from threading import Event, Thread

from experiments.crypto.stage08 import BINARY
from experiments.crypto.stage76 import supervise


def main():
    binary = BINARY.resolve(strict=True)
    if len(sys.argv) == 3 and sys.argv[1] == "key":
        subprocess.run(
            [binary.with_name("trivial_guard"), "key", sys.argv[2]],
            check=True, timeout=20,
        )
        return
    public, output, cancel = map(Path, sys.argv[1:4])
    timeout = int(sys.argv[4])
    if not 1 <= timeout <= 180:
        raise ValueError("Invalid local diagnostic timeout")
    if cancel.exists():
        return
    context = json.loads((public / "request.json").read_text())["context"]
    subprocess.run(
        [binary.with_name("trivial_guard"), "inputs", public, str(context)],
        check=True, timeout=10,
    )
    stop = Event()

    def watch():
        while not stop.wait(0.2):
            if cancel.exists():
                os.kill(os.getpid(), signal.SIGINT)
                return

    watcher = Thread(target=watch, daemon=True)
    watcher.start()
    try:
        evaluation, resources = supervise(
            [str(binary), "evaluate", str(public), str(output)], public, output, timeout, 2
        )
        (output / "resources.json").write_text(json.dumps({
            "completed_steps": evaluation["completed_iterations"],
            "peak_rss_bytes": resources.get("peak_rss_bytes"),
            "minimum_guest_bytes": resources.get("guest_min_bytes"),
            "minimum_host_bytes": resources.get("host_min_bytes"),
            "worker_cpu_seconds": resources.get("worker_cpu_seconds"),
        }))
    finally:
        stop.set()
        watcher.join()


if __name__ == "__main__":
    main()
