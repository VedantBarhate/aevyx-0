import json

import httpx
import pytest

from playground import inference
from playground.history import replay, table
from playground.model_loader import CHECKPOINT, CHECKPOINT_SHA, Q16_ARCHIVE, Q16_SHA, identity, load_model


@pytest.fixture(scope="module")
def loaded():
    return load_model()


def test_frozen_artifacts_and_real_greedy_output(loaded):
    _, model = loaded
    assert model["sha256"] == CHECKPOINT_SHA
    assert model["parameters"] == 1240
    assert identity(Q16_ARCHIVE, Q16_SHA)["bytes"] > 0
    reply = inference.run("plaintext", "", 2, loaded=loaded)
    assert reply["token_ids"] == [19, 7]
    assert reply["continuation"] == "th"
    assert len(reply["steps"][0]["logits"]) == 32
    assert reply["metrics"]["tokens_per_second"] > 0
    assert reply["steps"][0]["timing"]["forward"] > 0


def test_missing_and_wrong_checkpoint_fail_before_loading(tmp_path):
    path = tmp_path / CHECKPOINT.name
    with pytest.raises(FileNotFoundError, match="Missing frozen artifact"):
        load_model(path)
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_model(path)


def test_prompt_keeps_trailing_rows_and_reassigns_position():
    details = inference.prompt_details("A" * 20)
    assert details["ids"][0] == details["bos"] == 30
    assert len(details["ids"]) == 21
    assert len(details["retained"]) == 16
    assert details["truncated"] == 5
    assert details["positions"] == list(range(16))
    with pytest.raises(ValueError, match="Unsupported character"):
        inference.prompt_details("😊")


def test_bos_exclusion_and_eos_stop(loaded, monkeypatch):
    import torch

    model, _ = loaded
    scores = torch.zeros((1, 32))
    scores[0, 30], scores[0, 31] = 100, 99
    monkeypatch.setattr(model, "forward_last_embeddings", lambda _: scores)
    reply = inference.run("plaintext", "the cat", 3, loaded=loaded)
    assert reply["token_ids"] == [31]
    assert reply["stop_reason"] == "EOS"
    assert reply["continuation"] == ""


def test_ckks_connection_errors_do_not_fall_back(tmp_path, monkeypatch):
    token = tmp_path / "token"
    token.write_text("a" * 32)

    def unreachable(self):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(inference.ResearchClient, "capabilities", unreachable)
    with pytest.raises(RuntimeError, match="Cannot reach the loopback"):
        inference.run("ckks", "", 1, token_file=token)
    with pytest.raises(RuntimeError, match="token file missing"):
        inference.run("ckks", "", 1, token_file=tmp_path / "missing")


def test_preparation_cannot_invoke_evaluator(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Preparation must stay offline")

    monkeypatch.setattr(inference, "ResearchClient", unexpected)
    reply = inference.run("tfhe", "", 2, verify=True)
    assert reply["classification"] == "Preparation only"
    assert "continuation" not in reply and "token_ids" not in reply
    assert [slot["token"] for slot in reply["trusted_reference"]["slots"]] == [19, 7]
    for mode, prompt, budget, diagnostic in (("tfhe", "", 20, False), ("tfhe", "x", 2, True),
                                              ("ckks", "", 2, True), ("unknown", "", 1, False)):
        with pytest.raises(ValueError):
            inference.run(mode, prompt, budget, diagnostic=diagnostic)


def test_ciphertext_preview_uses_actual_bytes_and_export_omits_private_data(loaded):
    from hashlib import sha256

    payload = bytes(range(80))
    view = inference.preview(payload)
    assert view == {"prefix_hex": payload[:24].hex(), "bytes": 80,
                    "sha256": sha256(payload).hexdigest()}
    result = inference.run("plaintext", "the cat", 1, loaded=loaded)
    safe = json.loads(inference.export(result))
    assert not {"input", "prompt", "token_ids", "continuation", "steps"} & safe.keys()
    assert safe["verification_scope"]
    assert json.loads(inference.export(result, include_text=True))["prompt"] == "the cat"


def test_historical_sources_have_separate_verification_labels():
    assert any(row["classification"] == "projected" for row in table("Performance and projections"))
    evidence = replay("Stage 9 — encrypted HTTP")
    assert evidence["public_trivial_tfhe"]["mode"] == "public_trivial_diagnostic"

@pytest.mark.parametrize("status, expected, cancelled", [
    ("running", TimeoutError, True),
    ("failed", RuntimeError, False),
])
def test_http_poll_timeout_and_backend_failure(status, expected, cancelled):
    from aevyx.research_client import ResearchClient

    calls = []

    def reply(request):
        calls.append(request.method)
        payload = {"job": "fixed"} if request.method == "POST" else {
            "status": "cancelled" if request.method == "DELETE" else status
        }
        return httpx.Response(200, json=payload)

    with ResearchClient("http://127.0.0.1:8765", "test-only") as api:
        api.http.close()
        api.http = httpx.Client(base_url="http://127.0.0.1:8765", transport=httpx.MockTransport(reply))
        with pytest.raises(expected):
            api.evaluate("session", "predict", {}, [b"fixture"], 0, 32)
    assert ("DELETE" in calls) is cancelled
    assert calls.count("POST") == 1


def test_auth_error_stays_in_ckks_mode(tmp_path, monkeypatch):
    token = tmp_path / "token"
    token.write_text("test-only")

    def denied(self):
        request = httpx.Request("GET", "http://127.0.0.1:8765/v1/capabilities")
        httpx.Response(401, request=request).raise_for_status()

    monkeypatch.setattr(inference.ResearchClient, "capabilities", denied)
    with pytest.raises(RuntimeError, match="HTTP 401"):
        inference.run("ckks", "", 1, token_file=token)
