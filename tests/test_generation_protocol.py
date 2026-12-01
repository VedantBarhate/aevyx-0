"""Cheap protocol robustness tests exercise actual framing and worker limits."""

import io
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from aevyx.crypto.protocol import MAX_PACKET, Session, _Meter, write, write_json
from aevyx.crypto.serialization import Packet


def session_fixture(request_id, response, metadata=None):
    stream = io.BytesIO()
    message = (
        dict(request=request_id, trace=[], error=None) if metadata is None else metadata
    )
    write_json(stream, message)
    if response is not None:
        write(stream, response.encode(), MAX_PACKET)
    stream.seek(0)
    session = Session.__new__(Session)
    session.session = "s"
    session.profile = "extended_precision"
    session.tx, session.rx = _Meter(io.BytesIO()), _Meter(stream)
    session.memory_samples = {}
    session.receipts = []
    session.process = None
    session._call = lambda action: action()
    return session


@pytest.mark.parametrize(
    "case",
    ["stale", "wrong_session", "wrong_width", "wrong_profile", "unexpected_type"],
)
def test_response_validation(monkeypatch, case):
    monkeypatch.setattr(
        "aevyx.crypto.protocol.uuid4", lambda: SimpleNamespace(hex="current")
    )
    packet = Packet(
        "other" if case == "wrong_session" else "s",
        "basic" if case == "wrong_profile" else "extended_precision",
        8 if case == "wrong_width" else 32,
        b"value",
    )
    fixture = session_fixture(
        "previous" if case == "stale" else "current",
        packet,
        {"request": "current", "trace": 12, "error": None}
        if case == "unexpected_type"
        else None,
    )
    fixture.process = SimpleNamespace(pid=0)
    # No platform process lookup is needed in these controlled framing tests.
    monkeypatch.setitem(sys.modules, "psutil", None)
    with pytest.raises(ValueError, match="identity|membership"):
        fixture.forward_last_encrypted(
            [Packet("s", "extended_precision", 32, b"input")]
        )
    assert fixture.receipts == []


def test_duplicate_response_cannot_complete_next_request(monkeypatch):
    requests = iter(("first", "second"))
    monkeypatch.setattr(
        "aevyx.crypto.protocol.uuid4", lambda: SimpleNamespace(hex=next(requests))
    )
    monkeypatch.setitem(sys.modules, "psutil", None)
    packet = Packet("s", "extended_precision", 32, b"ciphertext")
    fixture = session_fixture("first", packet)
    frame = fixture.rx.stream.getvalue()
    fixture.rx.stream = io.BytesIO(frame + frame)
    assert fixture.forward_last_encrypted([packet]) == (packet, [])
    with pytest.raises(ValueError, match="identity"):
        fixture.forward_last_encrypted([packet])
    assert len(fixture.receipts) == 1


def test_worker_timeout_reaps_process():
    session = Session.__new__(Session)
    session.process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    session.pool = ThreadPoolExecutor(max_workers=1)
    session.timeout = 0.01
    session.peak = {}
    session.memory_samples = {}
    try:
        with pytest.raises(TimeoutError):
            session._call(lambda: session.process.stdout.read(1))
    finally:
        session.close()
    assert session.process.poll() is not None
