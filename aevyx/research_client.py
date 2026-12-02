"""Trusted HTTP client and client-assisted encrypted generation."""

import io
import json
from time import monotonic, perf_counter, sleep
from urllib.parse import urlsplit

import httpx

from aevyx.research_wire import CKKS, MEDIA, META, digest, pack


class ResearchClient:
    def __init__(self, url, token):
        address = urlsplit(url)
        if (address.scheme != "http" or address.hostname != "127.0.0.1"
                or address.username or address.password or address.path not in ("", "/")
                or address.query or address.fragment):
            raise ValueError("Expected an HTTP IPv4 loopback URL")
        self.http = httpx.Client(
            base_url=url, headers={"Authorization": f"Bearer {token}"},
            timeout=195, trust_env=False,
        )

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.http.close()

    def capabilities(self):
        return self.http.get("/v1/capabilities").raise_for_status().json()

    def send(self, path, meta, data):
        return self.http.post(
            path, headers={META: json.dumps(meta), "Content-Type": MEDIA}, content=data,
        ).raise_for_status().json()

    def open(self, meta, public):
        return self.send("/v1/sessions", dict(meta, sha256=digest(public)), public)

    def job(self, session, job, *, cancel=False):
        method = self.http.delete if cancel else self.http.get
        return method(f"/v1/sessions/{session}/jobs/{job}").raise_for_status().json()

    def close(self, session):
        self.http.delete(f"/v1/sessions/{session}").raise_for_status()

    def evaluate(self, session, action, meta, ciphertexts, timeout, result_limit, *,
                 progress=None, cancelled=None):
        if cancelled is not None and cancelled():
            raise InterruptedError("Cancelled by trusted client")
        start = perf_counter()
        body = io.BytesIO()
        pack(body, ciphertexts)
        frame_seconds = perf_counter() - start
        path = f"/v1/sessions/{session}"
        start = perf_counter()
        job = self.send(f"{path}/{action}", meta, body.getvalue())["job"]
        submitted = perf_counter() - start
        job_path = f"{path}/jobs/{job}"
        deadline = monotonic() + timeout
        try:
            while True:
                status = self.http.get(job_path).raise_for_status().json()
                if progress is not None:
                    progress(status)
                if cancelled is not None and cancelled():
                    raise InterruptedError("Cancelled by trusted client")
                if status["status"] == "succeeded":
                    break
                if status["status"] not in {"queued", "running", "cancelling"}:
                    raise RuntimeError(f"Evaluation ended with status {status['status']}")
                if monotonic() >= deadline:
                    raise TimeoutError("Job did not complete within the client limit")
                sleep(0.2)
            start = perf_counter()
            output = bytearray()
            with self.http.stream("GET", f"{job_path}/result") as response:
                response.raise_for_status()
                if response.headers.get("content-type") != MEDIA:
                    raise ValueError("Expected binary evaluator result")
                for chunk in response.iter_bytes():
                    if len(output) + len(chunk) > result_limit:
                        raise ValueError("Evaluator result exceeds client limit")
                    output.extend(chunk)
            return bytes(output), dict(status, input_bytes=body.tell(), output_bytes=len(output),
                                       request_framing_seconds=frame_seconds,
                                       http_submit_seconds=submitted,
                                       http_download_seconds=perf_counter() - start)
        except (InterruptedError, KeyboardInterrupt, TimeoutError, httpx.TransportError):
            try:
                status = self.job(session, job, cancel=True)["status"]
                deadline = monotonic() + 8
                while status == "cancelling" and monotonic() < deadline:
                    sleep(0.2)
                    status = self.job(session, job)["status"]
            except httpx.HTTPError:
                pass
            raise


def private_generate(api, prompt, steps, *, verify=False, inspect_step=None,
                     progress=None, cancelled=None):
    import numpy as np

    from aevyx.crypto.client import Client
    from aevyx.crypto.generation_state import GenerationState
    from aevyx.crypto.protocol import MAX_PACKET
    from aevyx.crypto.serialization import Packet
    from aevyx.crypto.weights import load_bundle, reference
    from aevyx.research_wire import CKKS_MODEL
    from experiments.crypto.stage5 import greedy, profiles

    if len(prompt) > 4096 or not 1 <= steps <= 5:
        raise ValueError("Expected at most 4096 prompt characters and 1 to 5 tokens")
    state = GenerationState.start(prompt, steps)
    mode = api.capabilities()["modes"][CKKS]
    if not mode["available"] or mode["model"] != CKKS_MODEL or mode["profile"] != "extended_precision":
        raise RuntimeError("Compatible CKKS mode is unavailable")
    if cancelled is not None and cancelled():
        raise InterruptedError("Cancelled by trusted client")
    client_weights = load_bundle("client")
    original = load_bundle("original") if verify else None
    client = Client(profiles()[mode["profile"]])
    start = perf_counter()
    public = client.export_public()
    export_seconds = perf_counter() - start
    if cancelled is not None and cancelled():
        raise InterruptedError("Cancelled by trusted client")
    meta = dict(version=1, session=client.session, backend=CKKS,
                profile=client.profile.name, model=mode["model"])
    start = perf_counter()
    opened = api.open(meta, public)
    session = opened["session"]
    key_bytes = len(public)
    del public
    initialization = perf_counter() - start
    receipts = []
    try:
        while state.stop_reason is None:
            if cancelled is not None and cancelled():
                raise InterruptedError("Cancelled by trusted client")
            x = state.embed(client_weights)
            carriers = np.zeros((len(x), 32))
            carriers[:, :8], carriers[:, 8] = x, 1
            encryption = [{} for _ in carriers]
            rows = [client.encrypt(row, timing=timing).encode()
                    for row, timing in zip(carriers, encryption, strict=True)]
            callbacks = {}
            if progress is not None or cancelled is not None:
                callbacks = dict(progress=progress, cancelled=cancelled)
            if cancelled is not None and cancelled():
                raise InterruptedError("Cancelled by trusted client")
            result, receipt = api.evaluate(
                session, "predict", dict(meta, context=len(x), steps=1), rows,
                mode["timeout_seconds"] + 15, MAX_PACKET, **callbacks,
            )
            packet = Packet.decode(result)
            if packet.length != 32:
                raise ValueError("Unexpected result width")
            decryption = {}
            logits = client.decrypt(packet, timing=decryption)
            token, margin = greedy(logits)
            receipt.update(encryption=encryption, decryption=decryption, token=token, margin=margin)
            expected = None
            if verify:
                expected = reference(x, original)
                reference_token, _ = greedy(expected)
                receipt.update(reference_token=reference_token,
                               max_absolute_error=float(np.max(np.abs(logits - expected))))
            if inspect_step is not None:
                inspect_step(state.context, x, token, logits, expected, rows, result, receipt)
            receipts.append(receipt)
            state.append(token)
    finally:
        try:
            api.close(session)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 409:
                raise
    return {"continuation": state.continuation, "stop_reason": state.stop_reason,
            "key_bytes": key_bytes, "key_setup_seconds": client.setup_seconds,
            "key_export_seconds": export_seconds, "http_session_seconds": initialization,
            "public_worker": opened.get("public_worker"),
            "predictions": receipts}
