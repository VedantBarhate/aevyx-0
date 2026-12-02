"""Public-only adapters for the existing native evaluators."""

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from aevyx.config import ROOT
from aevyx.crypto.protocol import Session
from aevyx.crypto.serialization import Packet
from aevyx.research_wire import CKKS_MODEL, fingerprint, frames, pack, tfhe_inputs, tfhe_outputs

Q16_MODEL = ROOT / "runs/stage_07_4/model.json"
WSL_PYTHON = "./runs/stage_07/environment/openfhe-1.6/bin/python"
TFHE_BINARY = ROOT / "runs/stage_08/autonomous"


@dataclass(frozen=True)
class PublicContext:
    session: str
    profile: object
    archive: bytes

    def export_public(self):
        return self.archive


class CKKSBackend:
    model = CKKS_MODEL
    profile = "extended_precision"
    action = "predict"
    timeout = 180
    key_limit = 512 * 1024**2

    def initialize(self, meta, key):
        from experiments.crypto.stage5 import profiles

        public = PublicContext(meta.session, profiles()[self.profile], key.read_bytes())
        return Session(public, self.model, timeout=self.timeout)

    def evaluate(self, worker, meta, request, result, cancelled):
        with request.open("rb") as stream:
            rows = [Packet.decode(value) for value in frames(stream, meta.context)]
        for row in rows:
            row.check(worker.session, self.profile, 32)
            if row.length != 32:
                raise ValueError("Unexpected row width")
        if cancelled.exists():
            return {}
        packet, _ = worker.forward_last_encrypted(rows)
        result.write_bytes(packet.encode())
        return {"peak_bytes": worker.peak, "ipc": worker.receipts.pop()}

    def cancel(self, worker):
        if worker.process.poll() is None:
            worker.process.kill()

    def close(self, worker):
        worker.close()


def wsl_command(module, *args):
    root = ROOT.resolve()
    drive = root.drive[0].lower()
    prefix = f"/mnt/{drive}/{root.relative_to(root.anchor).as_posix()}"
    translated = [
        arg.resolve().relative_to(root).as_posix() if isinstance(arg, Path) else str(arg)
        for arg in args
    ]
    return ["wsl.exe", "--cd", prefix, "--", WSL_PYTHON, "-m", module, *translated]


class TFHEBackend:
    profile = "mixed"
    action = "generate"
    timeout = 180
    key_limit = 64 * 1024**2

    def __init__(self):
        from experiments.crypto.stage76 import MODEL_HASH

        if not TFHE_BINARY.is_file() or not (TFHE_BINARY.parent / "trivial_guard").is_file():
            raise ValueError("Stage 8 evaluator and Stage 9 trivial-input guard are required")
        if fingerprint(Q16_MODEL) != MODEL_HASH:
            raise ValueError("Frozen Q16 model identity mismatch")
        self.model = MODEL_HASH

    def initialize(self, meta, key):
        subprocess.run(
            wsl_command("experiments.crypto.stage09_tfhe", "key", key),
            check=True, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return meta, key

    def evaluate(self, worker, meta, request, result, cancelled):
        session, key = worker
        public = request.parent / "public"
        output = request.parent / "output"
        public.mkdir()
        output.mkdir()
        shutil.copyfile(Q16_MODEL, public / "model.json")
        shutil.copyfile(key, public / "server.bin")
        (public / "request.json").write_text(json.dumps({
            "version": 1, "model_sha256": self.model, "session": session.session,
            "context": meta.context, "steps": meta.steps, "profile": self.profile,
        }), encoding="utf-8")
        names = tfhe_inputs(meta.context)
        with request.open("rb") as stream:
            for name, value in zip(names, frames(stream, len(names)), strict=True):
                (public / name).write_bytes(value)
        command = wsl_command(
            "experiments.crypto.stage09_tfhe", public, output, cancelled, self.timeout
        )
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with result.open("wb") as stream:
            pack(stream, ((output / name).read_bytes() for name in tfhe_outputs(meta.steps)))
        return json.loads((output / "resources.json").read_text(encoding="utf-8"))

    def cancel(self, worker):
        # The per-job cancellation marker is read by the WSL supervisor.
        return

    def close(self, worker):
        return
