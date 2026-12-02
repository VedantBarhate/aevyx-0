"""Start the authenticated Stage 9 research API on IPv4 loopback."""

import argparse
import importlib.util
import json
import secrets
from pathlib import Path
from uuid import uuid4

import uvicorn

from aevyx.config import ROOT
from aevyx.crypto.weights import DIRECTORY
from aevyx.research_api import create_app
from aevyx.research_backends import CKKSBackend, TFHEBackend
from aevyx.research_wire import CKKS, TFHE, fingerprint


def main():
    settings = json.loads((ROOT / "configs/stage_09.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=settings["port"])
    spool_root = ROOT / settings["spool"]
    parser.add_argument("--token-file", type=Path, default=spool_root / "access-token")
    parser.add_argument("--create-token", action="store_true")
    parser.add_argument("--enable-tfhe", action="store_true")
    args = parser.parse_args()
    if args.create_token:
        import os

        args.token_file.parent.mkdir(parents=True, exist_ok=True)
        with os.fdopen(os.open(args.token_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
            stream.write(secrets.token_urlsafe(32) + "\n")
        return
    backends = {}
    ckks = CKKSBackend()
    weights = DIRECTORY / "evaluator.npz"
    if (CKKS in settings["enabled_modes"] and importlib.util.find_spec("tenseal")
            and weights.is_file() and fingerprint(weights) == ckks.model):
        backends[CKKS] = ckks
    if args.enable_tfhe:
        backends[TFHE] = TFHEBackend()
    token = args.token_file.read_text(encoding="utf-8").strip()
    spool = spool_root / f"spool-{uuid4().hex}"
    print(json.dumps({
        "url": f"http://127.0.0.1:{args.port}", "authentication": settings["authentication"],
        "modes": {name: {"model": backend.model, "timeout_seconds": backend.timeout}
                  for name, backend in backends.items()},
        "autonomous_policy": "explicit_public_trivial_diagnostics_only",
        "native_concurrency": settings["max_native_jobs"], "sessions": settings["max_sessions"],
    }), flush=True)
    uvicorn.run(
        create_app([token], spool, backends, ttl=settings["idle_seconds"],
                   max_sessions=settings["max_sessions"]),
        host="127.0.0.1", port=args.port,
        access_log=False, limit_concurrency=16, timeout_keep_alive=5,
    )


if __name__ == "__main__":
    main()
