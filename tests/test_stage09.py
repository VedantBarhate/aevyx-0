import io
import json
from threading import Event
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient

from aevyx.research_api import create_app
from aevyx.research_wire import CKKS, CKKS_MODEL, MEDIA, META, digest, frames, pack

TOKEN = "a" * 40
OTHER = "b" * 40
META_BASE = dict(version=1, backend=CKKS, model=CKKS_MODEL,
                 profile="extended_precision", session="a" * 32)


class Backend:
    model = CKKS_MODEL
    profile = "extended_precision"
    action = "predict"
    timeout = 2
    key_limit = 64

    def __init__(self):
        self.started = Event()
        self.release = Event()
        self.closed = Event()
        self.calls = 0

    def initialize(self, meta, key):
        if key.read_bytes() != b"public":
            raise ValueError("unexpected key")
        return object()

    def evaluate(self, worker, meta, request, result, cancelled):
        self.calls += 1
        self.started.set()
        assert self.release.wait(2)
        with request.open("rb") as stream:
            payload, = frames(stream, 1)
        result.write_bytes(payload)
        return {"mock": True}

    def cancel(self, worker):
        self.release.set()

    def close(self, worker):
        self.closed.set()


def headers(meta, token=TOKEN):
    return {META: json.dumps(meta), "Content-Type": MEDIA, "Authorization": f"Bearer {token}"}


@pytest.fixture
def service(tmp_path):
    backend = Backend()
    path = tmp_path / "spool"
    with TestClient(create_app([TOKEN, OTHER], path, {CKKS: backend}, ttl=0.5)) as client:
        yield client, backend, path
    assert not path.exists()


def create(client):
    response = client.post("/v1/sessions", content=b"public",
                           headers=headers(dict(META_BASE, sha256=digest(b"public"))))
    assert response.status_code == 201, response.text
    return "/v1/sessions/" + response.json()["session"]


def submit(client, path, *, meta=None, payload=None):
    if payload is None:
        data = io.BytesIO()
        pack(data, [b"mock"])
        payload = data.getvalue()
    return client.post(path + "/predict", content=payload,
                       headers=headers(meta or dict(META_BASE, context=1, steps=1)))


def await_state(client, path, expected):
    deadline = monotonic() + 3
    while monotonic() < deadline:
        response = client.get(path, headers=headers({}))
        assert response.status_code == 200
        if response.json()["status"] == expected:
            return response.json()
        sleep(0.02)
    pytest.fail(f"Job did not reach {expected}")


def test_auth_ownership_and_binary_result(service):
    client, backend, root = service
    assert client.get("/health").status_code == 200
    assert client.get("/v1/capabilities").status_code == 401
    assert client.get("/v1/capabilities", headers=headers({})).json()["modes"][CKKS]["available"]
    path = create(client)
    assert client.get(path, headers=headers({}, OTHER)).status_code == 404
    assert client.delete(path, headers=headers({}, OTHER)).status_code == 404
    response = submit(client, path)
    assert response.status_code == 202
    job = path + "/jobs/" + response.json()["job"]
    assert backend.started.wait(2)
    assert client.get(job + "/result", headers=headers({})).status_code == 409
    assert client.get(job + "/result", headers=headers({}, OTHER)).status_code == 404
    assert client.delete(job, headers=headers({}, OTHER)).status_code == 404
    assert submit(client, path).status_code == 429
    backend.release.set()
    await_state(client, job, "succeeded")
    result = client.get(job + "/result", headers=headers({}))
    assert result.headers["content-type"] == MEDIA and result.content == b"mock"
    assert client.delete(path, headers=headers({})).status_code == 204
    assert backend.closed.is_set() and not list(root.iterdir())


def test_invalid_payloads_do_not_initialize_or_upload(service):
    client, backend, root = service
    key_meta = dict(META_BASE, sha256=digest(b"public"))
    assert client.post("/v1/sessions", headers=headers(key_meta), content=b"x"*65).status_code == 413
    assert client.post("/v1/sessions", headers=headers(key_meta), content=b"wrong").status_code == 422
    assert client.post("/v1/sessions", headers=headers(dict(key_meta, prompt="x")),
                       content=b"public").status_code == 422
    assert not list(root.iterdir())
    path = create(client)
    for changes in ({"session": "b"*32}, {"profile": "unknown"}, {"context": 17},
                    {"version": True}, {"model": "b"*64}, {"backend": "autonomous_tfhe"}):
        assert submit(client, path, meta=dict(META_BASE, context=1, steps=1) | changes).status_code == 422
    assert backend.calls == 0


def test_cancel_hides_partial_result_and_invalidates_ckks_worker(service):
    client, backend, _ = service
    path = create(client)
    job = path + "/jobs/" + submit(client, path).json()["job"]
    assert backend.started.wait(2)
    assert client.delete(job, headers=headers({})).status_code == 200
    await_state(client, job, "cancelled")
    assert client.get(job + "/result", headers=headers({})).status_code == 409
    assert submit(client, path).status_code == 409


def test_expiration_releases_worker(service):
    client, backend, root = service
    path = create(client)
    assert backend.closed.wait(3)
    assert client.get(path, headers=headers({})).status_code == 404
    assert not list(root.iterdir())


def test_wire_rejects_truncation_oversized_frames_and_trailing_bytes():
    good = io.BytesIO()
    pack(good, [b"valid"])
    data = good.getvalue()
    assert frames(io.BytesIO(data), 1) == [b"valid"]
    for bad in (data[:-1], b"\xff" * 8, data + b"trailing"):
        with pytest.raises((EOFError, ValueError)):
            frames(io.BytesIO(bad), 1)
