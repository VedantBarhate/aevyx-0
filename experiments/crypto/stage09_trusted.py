"""Invoke a trusted Stage 8 role in the existing Linux environment."""

import json
import sys
from pathlib import Path

from experiments.crypto.stage08 import BINARY
from experiments.crypto.stage76 import role


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode not in {"setup-trivial", "verify"}:
        raise ValueError("Unsupported diagnostic role")
    print(json.dumps(role(BINARY.resolve(strict=True), mode,
                          *(Path(arg).resolve() for arg in sys.argv[2:]), timeout=50)))
