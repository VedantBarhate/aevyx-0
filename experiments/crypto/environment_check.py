"""Verify the native CKKS backend and immutable research inputs."""
import platform
import struct
import subprocess
import sys
from importlib.metadata import version

import torch

from aevyx.config import ROOT
from aevyx.crypto.context import backend
from experiments.crypto.compare_profiles import save
from experiments.crypto.model_fixtures import CHECKPOINT, CHECKPOINT_SHA, sha
from experiments.preserve import DATA_HASHES
from experiments.protocol import ORIGINAL, ORIGINAL_SHA


def main() -> None:
    """Record actual backend versions, CPU identities, and pre-existing package conflicts."""
    ts = backend()
    if struct.calcsize("P") != 8 or torch.version.cuda is not None or torch.version.hip is not None:
        raise RuntimeError("Expected the verified 64-bit CPU environment")
    stage2 = ROOT/"checkpoints"
    expected = DATA_HASHES | {
        ORIGINAL.relative_to(ROOT).as_posix(): ORIGINAL_SHA,
        (ORIGINAL.parent/"aevyx0_last.pt").relative_to(ROOT).as_posix(): ORIGINAL_SHA,
        (stage2/"aevyx0_best.pt").relative_to(ROOT).as_posix(): ORIGINAL_SHA,
        (stage2/"aevyx0_last.pt").relative_to(ROOT).as_posix(): ORIGINAL_SHA,
        CHECKPOINT.relative_to(ROOT).as_posix(): CHECKPOINT_SHA,
    }
    actual = {name: sha(ROOT/name) for name in expected}
    if actual != expected:
        raise RuntimeError("Existing artifact identities changed")
    result = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True,
                            text=True, timeout=60)
    save("environment/verified.json", dict(
        platform=platform.platform(), processor=platform.processor(), python=platform.python_version(),
        cpu_only=True, versions={name: version(name) for name in ("torch", "numpy", "PyYAML", "pytest", "tenseal")},
        imported_tenseal=ts.__version__, pip_check_exit=result.returncode,
        pip_check=result.stdout.splitlines(), pip_check_stderr=result.stderr.splitlines(), hashes=actual,
    ))
    print(f"Verified native TenSEAL {ts.__version__}, CPU environment and {len(actual)} artifact hashes.")


if __name__ == "__main__":
    main()
