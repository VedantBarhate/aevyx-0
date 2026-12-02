"""Local inference and explicitly classified evidence for the demonstration."""

import json
from datetime import datetime, timezone
from time import perf_counter

import httpx
import numpy as np

from aevyx.config import ROOT, load_config
from aevyx.crypto.serialization import Packet
from aevyx.research_client import ResearchClient, private_generate
from aevyx.research_wire import digest
from aevyx.tokenizer import CharacterTokenizer
from playground.model_loader import CHECKPOINT_SHA, Q16_ARCHIVE, Q16_SHA, identity

MODES = {
    "plaintext": "Plaintext",
    "ckks": "Private CKKS",
    "tfhe": "Experimental Autonomous TFHE-rs",
}
LIMITS = {"plaintext": 64, "ckks": 5, "tfhe": 3}
TOKEN_FILE = ROOT / "runs/stage_09/access-token"
URL = "http://127.0.0.1:8765"
START_SERVER = "python -m scripts.aevyx_server"


def prompt_details(prompt):
    if len(prompt) > 4096:
        raise ValueError("Use a prompt of at most 4096 characters.")
    size = load_config()["model"]["context_length"]
    start = perf_counter()
    tokenizer = CharacterTokenizer()
    ids = tokenizer.encode(prompt, add_bos=True)
    retained = ids[-size:]
    return {"normalized": tokenizer.decode(ids), "ids": ids, "bos": tokenizer.bos_id,
            "retained": retained, "truncated": len(ids) - len(retained),
            "positions": list(range(len(retained))), "seconds": perf_counter() - start}


def preview(packet):
    return {"prefix_hex": packet[:24].hex(), "bytes": len(packet), "sha256": digest(packet)}


def logits_comparison(logits, reference, selected):
    actual = np.asarray(logits)
    baseline = np.asarray(reference)
    error = np.abs(actual - baseline)
    eligible = [index for index in range(len(actual)) if index != CharacterTokenizer.bos_id]
    winner = max(eligible, key=lambda index: baseline[index])
    return {"mae": float(error.mean()), "max_error": float(error.max()),
            "reference_winner": winner, "winner_agrees": winner == selected}


def run(mode, prompt, steps, *, loaded=None, verify=False, diagnostic=False,
        url=URL, token_file=TOKEN_FILE, progress=None, cancelled=None):
    if mode not in MODES or type(steps) is not int or not 1 <= steps <= LIMITS[mode]:
        raise ValueError("Choose an execution mode and a valid token budget.")
    if diagnostic and (mode != "tfhe" or prompt != "" or steps != 2):
        raise ValueError("The public-trivial diagnostic uses the frozen empty prompt and two steps.")
    started = perf_counter()
    details = prompt_details(prompt)
    result = {"mode": mode, "prompt": prompt, "input": details, "budget": steps,
              "reference_requested": verify,
              "timestamp": datetime.now(timezone.utc).isoformat(), "model": "Aevyx-0R",
              "checkpoint_sha256": CHECKPOINT_SHA, "steps": [], "metrics": {}}
    trace = result["steps"]
    if mode == "plaintext":
        import psutil

        from aevyx.generation import generate

        if loaded is None:
            from playground.model_loader import load_model

            loaded = load_model()
        model, info = loaded
        process = psutil.Process()
        peak = process.memory_info().rss

        def inspect(token, context, embeddings, logits, timing):
            nonlocal peak
            if cancelled and cancelled():
                raise InterruptedError("Cancelled by trusted client")
            peak = max(peak, process.memory_info().rss)
            trace.append({"token": token, "context": context.tolist(),
                          "embeddings": embeddings.tolist(), "logits": logits.tolist(), "timing": timing})

        start = perf_counter()
        _, continuation, eos = generate(model, CharacterTokenizer(), prompt, steps, observe=inspect)
        result.update(classification="Live plaintext inference", continuation=continuation,
                      token_ids=[step["token"] for step in trace], stop_reason="EOS" if eos else "Budget")
        result["metrics"].update(model_load_seconds=info["load_seconds"],
                                 generation_seconds=perf_counter() - start,
                                 sampled_trusted_process_rss_bytes=peak)
    elif mode == "tfhe" and not diagnostic:
        from experiments.crypto.stage08 import fixture
        from experiments.crypto.stage74 import load

        q16 = identity(Q16_ARCHIVE, Q16_SHA)
        model = load()
        rows = [model["tensors"]["tokens"][token] for token in details["retained"]]
        result.update(classification="Preparation only", q16=q16, q16_rows=rows)
        if verify:
            result["trusted_reference"] = fixture(model, details["retained"], steps)["integer"]
    else:
        try:
            credential = token_file.read_text(encoding="utf8").strip()
        except FileNotFoundError:
            raise RuntimeError(f"Stage 9 token file missing. Create it with {START_SERVER} --create-token.") from None

        def inspect(context, embeddings, token, logits, reference, request, response, receipt):
            item = {"token": token, "context": context, "embeddings": embeddings.tolist(),
                    "logits": logits.tolist(), "receipt": receipt,
                    "request_ciphertext": preview(Packet.decode(request[0]).data),
                    "response_ciphertext": preview(Packet.decode(response).data),
                    "request_ciphertexts": len(request)}
            if reference is not None:
                item.update(reference_logits=reference.tolist(),
                            comparison=logits_comparison(logits, reference, token))
            trace.append(item)

        try:
            with ResearchClient(url, credential) as api:
                if mode == "ckks":
                    evidence = private_generate(
                        api, prompt, steps, verify=verify, inspect_step=inspect,
                        progress=progress, cancelled=cancelled,
                    )
                    result.update(classification="Live private CKKS · client-assisted",
                                  continuation=evidence["continuation"],
                                  token_ids=[step["token"] for step in trace],
                                  stop_reason=evidence["stop_reason"])
                    result["metrics"].update({k: v for k, v in evidence.items()
                                              if k not in {"continuation", "stop_reason", "predictions"}})
                    result["metrics"]["session_reuse"] = len(trace) > 1
                else:
                    from experiments.crypto.stage09_smoke import tfhe_smoke

                    def inspect_tfhe(embedding, count, token, receipt):
                        trace.append({"context": details["retained"], "receipt": receipt,
                                      "request_ciphertexts": count,
                                      "request_ciphertext": preview(embedding),
                                      "response_ciphertext": preview(token)})

                    evidence = tfhe_smoke(api, inspect_payload=inspect_tfhe,
                                          progress=progress, cancelled=cancelled)
                    result.update(classification="Live public-trivial TFHE-rs diagnostic", diagnostic=evidence)
                    result["metrics"].update(key_bytes=evidence["key_bytes"],
                                             http_session_seconds=evidence["http_session_seconds"])
                    slots = evidence["verification"]["decoded"]["slots"]
                    result.update(token_ids=[slot["token"] for slot in slots if slot["active"]],
                                  continuation=CharacterTokenizer().decode(
                                      slot["token"] for slot in slots if slot["visible"]))
        except httpx.RequestError:
            raise RuntimeError(f"Cannot reach the loopback evaluation server at {url}. Start it with {START_SERVER}.") from None
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"Evaluation API returned HTTP {exc.response.status_code}. Check the token and backend configuration.") from None
    result["metrics"]["total_seconds"] = perf_counter() - started
    result["metrics"]["tokenization_seconds"] = details["seconds"]
    result["metrics"]["completed_tokens"] = len(result.get("token_ids", []))
    result["verification_scope"] = {
        "plaintext": "Frozen checkpoint verified by SHA-256",
        "ckks": "Native CKKS with trusted decryption and selection per token",
        "tfhe": ("Public-trivial fixture verified after the complete run" if diagnostic
                 else "Trusted local preparation. Private multi-token verification remains deferred."),
    }[mode]
    if result["metrics"]["completed_tokens"]:
        result["metrics"]["tokens_per_second"] = (
            result["metrics"]["completed_tokens"] / result["metrics"]["total_seconds"]
        )
    return result


def export(result, *, include_text=False):
    payload = {key: result[key] for key in ("timestamp", "model", "checkpoint_sha256", "mode",
                                            "classification", "verification_scope", "budget", "metrics")}
    payload["context_length"] = len(result["input"]["retained"])
    payload["numerical_errors"] = [{k: item["comparison"][k] for k in ("mae", "max_error", "winner_agrees")}
                                    for item in result["steps"] if "comparison" in item]
    for name in ("input_bytes", "output_bytes", "http_submit_seconds", "http_download_seconds", "seconds"):
        values = [item["receipt"][name] for item in result["steps"] if name in item.get("receipt", {})]
        if values:
            payload.setdefault("transport_totals", {})[name] = sum(values)
    if "diagnostic" in result:
        verification = result["diagnostic"]["verification"]
        payload["numerical_errors"].append(
            {name: verification[name] for name in ("mae", "max_error", "logits_exact")}
        )
    if include_text:
        payload.update({k: result[k] for k in ("prompt", "continuation", "token_ids") if k in result})
    return json.dumps(payload, indent=2, allow_nan=False)
