"""Authenticated loopback API for opaque, bounded encrypted jobs."""

import hmac
import json
import shutil
from asyncio import timeout
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, RLock, Thread
from time import monotonic
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse

from aevyx.crypto.protocol import MAX_PACKET
from aevyx.research_wire import CKKS, MEDIA, META, TFHE, fingerprint

ACTIVE = {"queued", "running", "cancelling"}


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1, le=1)
    backend: str = Field(min_length=1, max_length=32)
    model: str = Field(pattern=r"^[a-f0-9]{64}$")
    session: str = Field(pattern=r"^[a-f0-9]{32}$")
    profile: str = Field(min_length=1, max_length=32)


class KeyMetadata(Metadata):
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class JobMetadata(Metadata):
    context: int = Field(ge=1, le=16)
    steps: int = Field(ge=1, le=3)


def metadata(request, schema):
    header = request.headers.get(META, "")
    try:
        if not 1 <= len(header) <= 2048:
            raise ValueError
        return schema.model_validate_json(header)
    except (ValueError, ValidationError):
        raise HTTPException(422, "Invalid protocol metadata") from None


async def receive(request, path, limit):
    if request.headers.get("content-type") != MEDIA:
        raise HTTPException(415, "Expected binary payload")
    length = request.headers.get("content-length", "")
    if not length.isascii() or not length.isdecimal() or len(length) > 10:
        raise HTTPException(411, "Content-Length required")
    expected = int(length)
    if not 1 <= expected <= limit:
        raise HTTPException(413, "Payload exceeds limit")
    if shutil.disk_usage(path.parent).free < 512 * 1024**2 + expected:
        raise HTTPException(507, "Insufficient spool space")
    received = 0
    try:
        async with timeout(45):
            with path.open("xb") as output:
                async for chunk in request.stream():
                    received += len(chunk)
                    if received > expected:
                        raise HTTPException(400, "Payload length mismatch")
                    await run_in_threadpool(output.write, chunk)
    except TimeoutError:
        raise HTTPException(408, "Upload timed out") from None
    if received != expected:
        raise HTTPException(400, "Payload length mismatch")


@dataclass
class Job:
    root: Path
    meta: JobMetadata
    status: str = "queued"
    elapsed: float = 0.0
    started: float | None = None
    metrics: dict = field(default_factory=dict)
    readers: int = 0

    @property
    def cancel_path(self):
        return self.root / "cancel"

    def info(self):
        result = {"job": self.root.name, "status": self.status, "seconds": self.elapsed,
                  "steps": self.meta.steps, "metrics": self.metrics}
        if self.started is not None and self.status in ACTIVE:
            result["seconds"] = monotonic() - self.started
            if self.meta.backend == TFHE:
                try:
                    data = json.loads((self.root / "output/resources.json").read_text())
                    result["metrics"] = {
                        key: data[key] for key in (
                            "peak_rss_bytes", "worker_cpu_seconds",
                            "guest_min_bytes", "host_min_bytes", "step",
                            "completed_iterations", "completed_in_phase", "total_in_phase",
                        ) if type(data.get(key)) in (int, float)
                    }
                    phase = data.get("phase", "")
                    if isinstance(phase, str) and len(phase) <= 64 and phase.replace("-", "").isalnum():
                        result["metrics"]["phase"] = phase
                except (OSError, ValueError):
                    pass
        return result


@dataclass
class PublicSession:
    owner: int
    root: Path
    meta: KeyMetadata
    backend: object
    worker: object = None
    busy: bool = True
    usable: bool = True
    touched: float = field(default_factory=monotonic)
    jobs: dict = field(default_factory=dict)


def create_app(tokens, root, backends, *, ttl=600, max_sessions=4):
    if (not tokens or len(set(tokens)) != len(tokens)
            or any(len(token) < 32 or not token.isascii() for token in tokens)):
        raise ValueError("A local bearer token must contain at least 32 ASCII characters")
    root.mkdir(parents=True, exist_ok=False)
    sessions = {}
    lock = RLock()
    stop = Event()
    pool = ThreadPoolExecutor(max_workers=1)

    def owner(request):
        credential = request.headers.get("authorization", "").encode()
        for index, token in enumerate(tokens):
            if hmac.compare_digest(credential, f"Bearer {token}".encode()):
                return index
        raise HTTPException(401, "Authentication required", {"WWW-Authenticate": "Bearer"})

    def find(request, sid):
        user = owner(request)
        session = sessions.get(sid)
        if session is None or session.owner != user:
            raise HTTPException(404, "Session unavailable")
        session.touched = monotonic()
        return session

    def find_job(request, sid, jid):
        session = find(request, sid)
        if jid not in session.jobs:
            raise HTTPException(404, "Job unavailable")
        return session, session.jobs[jid]

    def cancel(session, job):
        if job.status not in ACTIVE or job.status == "cancelling":
            return
        job.cancel_path.touch()
        if job.status == "running":
            session.backend.cancel(session.worker)
            if session.meta.backend == CKKS:
                session.usable = False
        job.status = "cancelling"

    def drop(session):
        sessions.pop(session.root.name)
        try:
            if session.worker is not None:
                session.backend.close(session.worker)
        finally:
            shutil.rmtree(session.root)

    def sweep():
        while not stop.wait(min(ttl, 5)):
            with lock:
                for session in list(sessions.values()):
                    if session.busy:
                        continue
                    if monotonic() - session.touched <= ttl:
                        continue
                    for job in session.jobs.values():
                        cancel(session, job)
                    if not session.busy and not any(
                        j.status in ACTIVE or j.readers for j in session.jobs.values()
                    ):
                        drop(session)

    @asynccontextmanager
    async def lifespan(_):
        reaper = Thread(target=sweep, daemon=True)
        reaper.start()
        try:
            yield
        finally:
            stop.set()
            await run_in_threadpool(reaper.join)
            with lock:
                for session in sessions.values():
                    for job in session.jobs.values():
                        cancel(session, job)
            await run_in_threadpool(pool.shutdown)
            with lock:
                for session in list(sessions.values()):
                    drop(session)
            shutil.rmtree(root)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/v1/capabilities")
    def capabilities(request: Request):
        owner(request)
        return {"version": 1, "vocabulary": 32, "max_context": 16, "parameters": 1240,
                "limits": {"sessions": max_sessions, "idle_seconds": ttl, "workers": 1,
                           "retained_jobs_per_session": 16, "job_upload_bytes": 128 * 1024**2},
                "modes": {
                    mode: {
                        "available": mode in backends,
                        "verification": (
                            "client_assisted_native" if mode == CKKS else
                            "public_trivial_only_private_multi_token_pending"
                        ),
                        **({"profile": backend.profile, "model": backend.model,
                            "timeout_seconds": backend.timeout,
                            "max_job_steps": 1 if mode == CKKS else 3,
                            "max_key_bytes": backend.key_limit} if backend else {}),
                    } for mode, backend in ((name, backends.get(name))
                                              for name in (CKKS, TFHE))
                }}

    @app.post("/v1/sessions", status_code=201)
    async def initialize(request: Request):
        user = owner(request)
        meta = metadata(request, KeyMetadata)
        backend = backends.get(meta.backend)
        if backend is None or (meta.model, meta.profile) != (backend.model, backend.profile):
            raise HTTPException(422, "Unsupported backend, model or profile")
        with lock:
            if len(sessions) >= max_sessions:
                raise HTTPException(429, "Session capacity reached")
            if meta.backend == CKKS and any(s.meta.backend == CKKS for s in sessions.values()):
                raise HTTPException(429, "CKKS worker capacity reached")
            directory = root / uuid4().hex
            directory.mkdir()
            session = PublicSession(user, directory, meta, backend)
            sessions[directory.name] = session
        key = directory / "evaluation-key.bin"
        try:
            await receive(request, key, backend.key_limit)
            if await run_in_threadpool(fingerprint, key) != meta.sha256:
                raise HTTPException(422, "Public material fingerprint mismatch")
            session.worker = await run_in_threadpool(backend.initialize, meta, key)
            if meta.backend == CKKS:
                key.unlink()
        except BaseException as error:
            with lock:
                drop(session)
            if isinstance(error, HTTPException) or not isinstance(error, Exception):
                raise
            raise HTTPException(422, "Public session initialization failed") from None
        with lock:
            session.busy = False
            session.touched = monotonic()
        response = {"session": directory.name, "backend": meta.backend, "key_sha256": meta.sha256}
        setup = getattr(session.worker, "setup", {})
        if meta.backend == CKKS and setup:
            response["public_worker"] = {
                name: setup[name] for name in ("context_seconds", "load_seconds", "has_secret")
            }
        return response

    @app.get("/v1/sessions/{sid}")
    def get_session(request: Request, sid: str):
        with lock:
            session = find(request, sid)
            return {"session": sid, "backend": session.meta.backend, "usable": session.usable,
                    "key_sha256": session.meta.sha256, "expires_after_idle_seconds": ttl}

    @app.delete("/v1/sessions/{sid}", status_code=204)
    def delete_session(request: Request, sid: str):
        with lock:
            session = find(request, sid)
            if session.busy or any(j.status in ACTIVE or j.readers for j in session.jobs.values()):
                raise HTTPException(409, "Session still has active work")
            drop(session)

    def execute(session, job):
        started = monotonic()
        with lock:
            if job.status == "cancelling":
                (job.root / "request.bin").unlink(missing_ok=True)
                job.status = "cancelled"
                return
            job.started = started
            job.status = "running"
        result = job.root / "result.bin"
        request_file = job.root / "request.bin"
        final = "succeeded"
        try:
            job.metrics = session.backend.evaluate(
                session.worker, job.meta, request_file, result, job.cancel_path
            )
        except (EOFError, ValueError):
            final = "invalid_ciphertext"
        except TimeoutError:
            final = "timed_out"
        except Exception:
            final = "failed"
        finally:
            request_file.unlink(missing_ok=True)
            for name in ("public", "output"):
                directory = job.root / name
                if directory.exists():
                    shutil.rmtree(directory)
            with lock:
                if job.status == "cancelling":
                    final = "cancelled"
                if final != "succeeded":
                    job.metrics = {}
                    result.unlink(missing_ok=True)
                    if session.meta.backend == CKKS:
                        process = getattr(session.worker, "process", None)
                        if process is not None and process.poll() is not None:
                            session.usable = False
                job.elapsed = monotonic() - started
                job.status = final
                session.touched = monotonic()

    @app.post("/v1/sessions/{sid}/{action}", status_code=202)
    async def submit(request: Request, sid: str, action: str):
        with lock:
            session = find(request, sid)
            meta = metadata(request, JobMetadata)
            if action != session.backend.action or (meta.backend, meta.model, meta.profile, meta.session) != (
                session.meta.backend, session.meta.model, session.meta.profile, session.meta.session
            ) or (meta.backend == CKKS and meta.steps != 1):
                raise HTTPException(422, "Request is incompatible with session")
            if not session.usable or session.busy:
                raise HTTPException(409, "Session unavailable for evaluation")
            if any(j.status in ACTIVE for j in session.jobs.values()) or len(session.jobs) >= 16:
                raise HTTPException(429, "Job capacity reached")
            session.busy = True
            job = Job(session.root / uuid4().hex, meta)
            job.root.mkdir()
        try:
            rows = meta.context * (1 if meta.backend == CKKS else 8)
            limit = rows * (MAX_PACKET + 8)
            await receive(request, job.root / "request.bin", min(limit, 128 * 1024**2))
        except BaseException:
            shutil.rmtree(job.root)
            raise
        else:
            with lock:
                session.jobs[job.root.name] = job
                pool.submit(execute, session, job)
                return {"job": job.root.name, "status": "queued"}
        finally:
            with lock:
                session.busy = False

    @app.get("/v1/sessions/{sid}/jobs/{jid}")
    def status(request: Request, sid: str, jid: str):
        with lock:
            _, job = find_job(request, sid, jid)
            return job.info()

    @app.delete("/v1/sessions/{sid}/jobs/{jid}")
    def cancel_job(request: Request, sid: str, jid: str):
        with lock:
            session, job = find_job(request, sid, jid)
            cancel(session, job)
            return job.info()

    @app.get("/v1/sessions/{sid}/jobs/{jid}/result")
    def download(request: Request, sid: str, jid: str):
        from starlette.background import BackgroundTask

        with lock:
            _, job = find_job(request, sid, jid)
            if job.status != "succeeded":
                raise HTTPException(409, "Complete encrypted result unavailable")
            job.readers += 1

        def release():
            with lock:
                job.readers -= 1

        return FileResponse(job.root / "result.bin", media_type=MEDIA,
                            background=BackgroundTask(release))

    return app
