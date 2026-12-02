"""Run the approved bounded Stage 9 smoke tests over actual TCP loopback."""

import argparse
import json
import secrets
import shutil
import socket
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path
from threading import Thread
from time import monotonic, perf_counter, sleep
from uuid import uuid4

import uvicorn

from aevyx.config import ROOT
from aevyx.research_api import create_app
from aevyx.research_backends import CKKSBackend, Q16_MODEL, TFHEBackend, wsl_command
from aevyx.research_client import ResearchClient, private_generate
from aevyx.research_wire import CKKS, TFHE, frames, tfhe_inputs, tfhe_outputs

RUN = ROOT / "runs/stage_09"


def tfhe_smoke(api, *, inspect_payload=None, progress=None, cancelled=None):
    if cancelled is not None and cancelled():
        raise InterruptedError("Cancelled by trusted client")
    reference = json.loads((ROOT / "runs/stage_08/trusted_reference.json").read_text())
    mode = api.capabilities()["modes"][TFHE]
    if not mode["available"] or mode["model"] != reference["model_sha256"] or mode["profile"] != "mixed":
        raise RuntimeError("Compatible public-trivial TFHE diagnostic is unavailable")
    RUN.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=RUN, prefix="trusted-smoke-") as directory:
        scratch = Path(directory)
        public, private, output = (scratch / name for name in ("public", "private", "out"))
        for path in (public, private, output):
            path.mkdir(mode=0o700)
        meta = dict(version=1, backend=TFHE, profile=mode["profile"], model=mode["model"],
                    session=uuid4().hex, context=1, steps=2)
        request = {key: meta[key] for key in ("version", "profile", "session", "context", "steps")}
        request["model_sha256"] = meta["model"]
        (public / "request.json").write_text(json.dumps(request))
        (private / "expected.json").write_text(json.dumps(reference["diagnostics"]))
        shutil.copyfile(Q16_MODEL, public / "model.json")

        def role(mode, *extra):
            command = wsl_command("experiments.crypto.stage09_trusted", mode, public, private, *extra)
            return json.loads(subprocess.run(
                command, capture_output=True, check=True, timeout=60,
            ).stdout)

        setup = role("setup-trivial")
        assert setup["input_encryptions"] == 0
        if cancelled is not None and cancelled():
            raise InterruptedError("Cancelled by trusted client")
        key = (public / "server.bin").read_bytes()
        start = perf_counter()
        session = api.open(
            {k: v for k, v in meta.items() if k not in {"context", "steps"}}, key
        )["session"]
        session_seconds = perf_counter() - start
        try:
            inputs = [(public / name).read_bytes() for name in tfhe_inputs(1)]
            callbacks = {}
            if progress is not None or cancelled is not None:
                callbacks = dict(progress=progress, cancelled=cancelled)
            raw, receipt = api.evaluate(
                session, "generate", meta, inputs, mode["timeout_seconds"] + 15,
                64 * 1024**2, **callbacks,
            )
            started = perf_counter()
            names = tfhe_outputs(2)
            for name, value in zip(names, frames(BytesIO(raw), len(names)), strict=True):
                (output / name).write_bytes(value)
            unpack_seconds = perf_counter() - started
            verified = role("verify", output)
            native = json.loads((output / "response.json").read_text())
            assert verified["exact"] and verified["decoded"] == reference["diagnostics"]["integer"]
            assert receipt["metrics"]["completed_steps"] == 2
            assert native["intermediate_client_calls"] == native["intermediate_decryptions"] == 0
            assert native["server_key_restores"] == 1
            if inspect_payload is not None:
                inspect_payload(inputs[0], len(inputs), (output / "token-0.bin").read_bytes(), receipt)
            del native["session"]
            return dict(mode="public_trivial_diagnostic", setup=setup, verification=verified, receipt=receipt,
                        native=native,
                        key_bytes=len(key), http_session_seconds=session_seconds,
                        result_unpack_seconds=unpack_seconds)
        finally:
            api.close(session)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=(CKKS, TFHE))
    args = parser.parse_args()
    RUN.mkdir(parents=True, exist_ok=True)
    backend = CKKSBackend() if args.mode == CKKS else TFHEBackend()
    token = secrets.token_urlsafe(32)
    app = create_app([token], RUN / f"smoke-spool-{uuid4().hex}", {args.mode: backend})
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]})
        startup = perf_counter()
        thread.start()
        try:
            deadline = monotonic() + 10
            while not server.started:
                if not thread.is_alive() or monotonic() > deadline:
                    raise RuntimeError("Loopback server failed to start")
                sleep(0.05)
            startup = perf_counter() - startup
            with ResearchClient(f"http://127.0.0.1:{port}", token) as api:
                if args.mode == CKKS:
                    evidence = private_generate(api, "", 2, verify=True)
                    first, second = evidence["predictions"]
                    assert evidence["public_worker"]["has_secret"] is False
                    assert first["token"] == 19
                    assert all(p["token"] == p["reference_token"] and p["max_absolute_error"] < 0.005
                               for p in (first, second))
                else:
                    evidence = tfhe_smoke(api)
        finally:
            server.should_exit = True
            thread.join()
    evidence["api_startup_seconds"] = startup
    (RUN / f"{args.mode}-http.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"{args.mode} verified over TCP loopback")


if __name__ == "__main__":
    main()
