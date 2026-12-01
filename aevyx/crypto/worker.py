"""Public evaluator process. Reads only evaluator decoder weights and ciphertexts."""

import os
import sys
from dataclasses import replace
from time import perf_counter

from aevyx.crypto.encrypted_model import EncryptedAevyxModel, EncryptedOperationError
from aevyx.crypto.evaluator import Evaluator
from aevyx.crypto.protocol import (
    MAX_KEY,
    MAX_PACKET,
    identity,
    read,
    read_json,
    write,
    write_json,
)
from aevyx.crypto.serialization import Packet
from aevyx.crypto.weights import load_bundle
from experiments.crypto.stage5 import profiles


def main() -> None:
    """Initialize once and execute independent prediction requests until EOF."""
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    init = read_json(stdin, {"version", "profile", "session", "model"})
    if (
        type(init["version"]) is not int
        or init["version"] != 1
        or not identity(init["session"], 32)
        or not identity(init["model"], 64)
        or init["profile"] not in profiles()
    ):
        raise ValueError("Invalid evaluator initialization metadata")
    public = read(stdin, MAX_KEY)
    start = perf_counter()
    weights = load_bundle("evaluator", identity=init["model"])
    loaded = perf_counter()
    profile = profiles()[init["profile"]]
    if len(sys.argv) == 2:
        profile = replace(profile, threads=int(sys.argv[1]))
    evaluator = Evaluator(profile, init["session"], public)
    del public
    model = EncryptedAevyxModel(evaluator, weights)
    write_json(
        stdout,
        dict(
            version=1,
            has_secret=evaluator.context.has_secret_key(),
            model=init["model"],
            pid=os.getpid(),
            load_seconds=loaded - start,
            context_seconds=perf_counter() - loaded,
        ),
    )
    stdout.flush()
    while stdin.peek(1):
        request = read_json(stdin, {"request", "session", "context"})
        size = request["context"]
        if (
            not identity(request["request"], 32)
            or request["session"] != init["session"]
            or type(size) is not int
            or not 1 <= size <= 16
        ):
            raise ValueError("Invalid prediction request metadata")
        packets = [Packet.decode(read(stdin, MAX_PACKET)) for _ in range(size)]
        try:
            packet, trace = model.forward_last_encrypted(packets)
        except (ValueError, EncryptedOperationError) as exc:
            write_json(
                stdout,
                dict(
                    request=request["request"],
                    trace=getattr(exc, "trace", []),
                    error=str(exc),
                ),
            )
        else:
            write_json(
                stdout, dict(request=request["request"], trace=trace, error=None)
            )
            write(stdout, packet.encode(), MAX_PACKET)
            del packet, trace
        finally:
            del packets
        stdout.flush()


if __name__ == "__main__":
    main()
