"""Windows-compatible stdio protocol for a public-only evaluator process."""
import json
import subprocess
import sys
from struct import Struct
from time import perf_counter

from aevyx.crypto.config import load_profiles
from aevyx.crypto.encrypted_ops import apply
from aevyx.crypto.evaluator import Evaluator
from aevyx.crypto.serialization import Packet

_FRAME = Struct("!Q")
_MAX_FRAME = 1024**3


def frames(*parts: bytes) -> bytes:
    """Write an explicit size before every binary frame."""
    return b"".join(_FRAME.pack(len(part)) + part for part in parts)


def read_frames(stream, count: int) -> list[bytes]:
    """Read exactly the expected number of bounded frames."""
    parts = []
    for _ in range(count):
        header = stream.read(_FRAME.size)
        if len(header) != _FRAME.size:
            raise ValueError("Truncated IPC header")
        length, = _FRAME.unpack(header)
        if not 0 < length <= _MAX_FRAME:
            raise ValueError("Invalid IPC frame length")
        part = stream.read(length)
        if len(part) != length:
            raise ValueError("Truncated IPC frame")
        parts.append(part)
    if stream.read(1):
        raise ValueError("Unexpected IPC data")
    return parts


def worker() -> None:
    """Accept an operation name, public context and ciphertext only."""
    operation, public, ciphertext = read_frames(sys.stdin.buffer, 3)
    request = json.loads(operation)
    if (not isinstance(request, dict) or set(request) != {"operation"} or
            request["operation"] not in {"square", "polynomial"}):
        raise ValueError("Unexpected evaluator operation specification")
    packet = Packet.decode(ciphertext)
    evaluator = Evaluator(load_profiles()[packet.profile], packet.session, public)
    start = perf_counter()
    vector = evaluator.load(packet)
    result = evaluator.export(apply(request["operation"], vector))
    sys.stdout.buffer.write(frames(json.dumps(dict(
        has_secret_key=evaluator.context.has_secret_key(), seconds=perf_counter() - start,
        request_fields=list(request), received_frames=["operation", "public_context", "ciphertext"],
    )).encode(), result.encode()))


def remote_operation(public: bytes, ciphertext: Packet, operation: str,
                     timeout: float = 120) -> tuple[Packet, dict]:
    """Execute a local evaluator with an explicit binary protocol and timeout."""
    from io import BytesIO

    request = frames(json.dumps({"operation": operation}).encode(), public, ciphertext.encode())
    result = subprocess.run([sys.executable, "-m", "experiments.crypto.process_isolation", "--worker"], input=request,
                            capture_output=True, timeout=timeout, check=True)
    metadata, packet = read_frames(BytesIO(result.stdout), 2)
    return Packet.decode(packet), json.loads(metadata)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        from experiments.crypto.compare_profiles import main

        main(["--section", "isolation", *sys.argv[1:]])
