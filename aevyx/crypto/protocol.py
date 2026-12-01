"""Bounded binary stdio for a persistent public evaluator."""

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from struct import Struct
from time import perf_counter
from uuid import uuid4

from aevyx.crypto.encrypted_model import EncryptedOperationError
from aevyx.crypto.serialization import Packet

_HEADER = Struct("!Q")
MAX_KEY = 512 * 1024**2
MAX_PACKET = 8 * 1024**2
MAX_JSON = 2 * 1024**2


class _Meter:
    """Count bytes actually read and written on one pipe."""

    def __init__(self, stream):
        self.stream = stream
        self.count = 0

    def write(self, value):
        count = self.stream.write(value)
        self.count += count
        return count

    def read(self, length):
        value = self.stream.read(length)
        self.count += len(value)
        return value

    def flush(self):
        self.stream.flush()


def write(stream, value: bytes, limit: int) -> None:
    """Write a header and a payload without concatenating them."""
    if not 1 <= len(value) <= limit:
        raise ValueError("Outbound frame exceeds its limit")
    stream.write(_HEADER.pack(len(value)))
    stream.write(value)


def read(stream, limit: int) -> bytes:
    """Read exactly one bounded frame."""
    header = stream.read(_HEADER.size)
    if len(header) != _HEADER.size:
        raise EOFError("Incomplete frame header")
    (size,) = _HEADER.unpack(header)
    if not 1 <= size <= limit:
        raise ValueError("Invalid frame length")
    payload = stream.read(size)
    if len(payload) != size:
        raise EOFError("Incomplete frame body")
    return payload


def write_json(stream, value: dict) -> None:
    """Send message metadata using an explicit JSON frame."""
    write(stream, json.dumps(value, allow_nan=False).encode(), MAX_JSON)


def read_json(stream, fields: set[str]) -> dict:
    """Reject unknown or missing fields."""
    data = json.loads(read(stream, MAX_JSON))
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("Unexpected IPC message fields")
    return data


def identity(value, length: int) -> bool:
    """Validate fixed-length lowercase hexadecimal metadata."""
    return (
        isinstance(value, str)
        and re.fullmatch(f"[0-9a-f]{{{length}}}", value) is not None
    )


class Session:
    """Own a subprocess and reuse its public context across requests."""

    def __init__(self, client, model_identity: str, *, timeout: float = 180) -> None:
        self.timeout = timeout
        self.session = client.session
        self.profile = client.profile.name
        self.process = subprocess.Popen(
            [sys.executable, "-m", "aevyx.crypto.worker", str(client.profile.threads)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.peak = {}
        self.tx, self.rx = _Meter(self.process.stdin), _Meter(self.process.stdout)
        self.receipts = []
        self.memory_samples = {}
        start = perf_counter()
        try:
            public = client.export_public()
            exported = perf_counter()

            def initialize():
                start_write = perf_counter()
                write_json(
                    self.tx,
                    dict(
                        version=1,
                        profile=client.profile.name,
                        session=self.session,
                        model=model_identity,
                    ),
                )
                write(self.tx, public, MAX_KEY)
                self.tx.flush()
                transfer_seconds = perf_counter() - start_write
                return read_json(
                    self.rx,
                    {
                        "version",
                        "has_secret",
                        "model",
                        "pid",
                        "load_seconds",
                        "context_seconds",
                    },
                ) | {"transfer_seconds": transfer_seconds}

            self.setup = self._call(initialize)
            if (
                self.setup["has_secret"] is not False
                or self.setup["version"] != 1
                or self.setup["model"] != model_identity
            ):
                raise ValueError("Invalid public evaluator acknowledgment")
            self.setup.update(
                public_bytes=len(public),
                export_seconds=exported - start,
                transfer_and_worker_seconds=perf_counter() - exported,
                sent_bytes=self.tx.count,
                received_bytes=self.rx.count,
            )
        except BaseException:
            self.close()
            raise

    def _call(self, action):
        """Wait with time and combined resident-memory limits."""
        try:
            import psutil
        except ImportError:
            psutil = None
        future = self.pool.submit(action)
        start = perf_counter()
        while True:
            try:
                return future.result(timeout=0.2)
            except KeyboardInterrupt:
                if self.process.poll() is None:
                    self.process.kill()
                raise
            except TimeoutError:
                if future.done():
                    return future.result()
                if psutil is not None:
                    try:
                        client = psutil.Process().memory_info().rss
                        worker = psutil.Process(self.process.pid).memory_info().rss
                    except psutil.Error:
                        pass
                    else:
                        for key, used in dict(
                            client=client, worker=worker, combined=client + worker
                        ).items():
                            self.peak[key] = max(used, self.peak.get(key, 0))
                            self.memory_samples[key] = used
                        if client + worker > 8 * 1024**3:
                            self.process.kill()
                            raise MemoryError(
                                "Combined CKKS working set exceeded 8 GiB"
                            )
                if perf_counter() - start > self.timeout:
                    self.process.kill()
                    raise TimeoutError("Public evaluator timed out")

    def forward_last_encrypted(self, rows):
        """Send encrypted rows to the existing worker and verify its response."""
        if not 1 <= len(rows) <= 16:
            raise ValueError("Expected 1–16 rows")
        request = uuid4().hex

        def exchange():
            def worker_cpu():
                try:
                    import psutil
                except ImportError:
                    return None
                try:
                    value = psutil.Process(self.process.pid).cpu_times()
                    return value.user + value.system
                except (psutil.Error, OSError):
                    return None

            cpu_before = worker_cpu()
            sent, received = self.tx.count, self.rx.count
            started = perf_counter()
            write_json(
                self.tx,
                dict(request=request, session=self.session, context=len(rows)),
            )
            for packet in rows:
                write(self.tx, packet.encode(), MAX_PACKET)
            self.tx.flush()
            sent_at = perf_counter()
            meta = read_json(self.rx, {"request", "trace", "error"})
            if meta["request"] != request or not isinstance(meta["trace"], list):
                raise ValueError("Evaluator request identity mismatch")
            if meta["error"] is not None:
                raise EncryptedOperationError(meta["error"], meta["trace"])
            diagnostics_bytes = self.rx.count - received
            packet = Packet.decode(read(self.rx, MAX_PACKET))
            if (
                packet.session != self.session
                or packet.profile != self.profile
                or packet.length != 32
            ):
                raise ValueError("Evaluator ciphertext membership or width mismatch")
            cpu_after = worker_cpu()
            self.receipts.append(
                dict(
                    request=request,
                    sent_bytes=self.tx.count - sent,
                    received_bytes=self.rx.count - received,
                    diagnostics_bytes=diagnostics_bytes,
                    send_seconds=sent_at - started,
                    worker_cpu_seconds=(
                        cpu_after - cpu_before
                        if cpu_before is not None and cpu_after is not None
                        else None
                    ),
                    resident_sample=dict(self.memory_samples),
                )
            )
            return packet, meta["trace"]

        return self._call(exchange)

    def close(self) -> None:
        """Close the input stream and reap or terminate the worker."""
        try:
            if self.process.poll() is None:
                try:
                    self.process.stdin.close()
                    self.process.wait(timeout=4)
                except (OSError, subprocess.TimeoutExpired):
                    self.process.kill()
                    self.process.wait()
        finally:
            self.pool.shutdown(wait=True)
            self.process.stdin.close()
            self.process.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
