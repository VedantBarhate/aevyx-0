"""Trusted numerical references and supervised Stage 8 execution."""

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
from time import monotonic

from aevyx.crypto.integer_backend.model import embeddings, forward
from aevyx.tokenizer import CharacterTokenizer
from benchmarks.radix_transformer import counts
from experiments.crypto.integer_width_analysis import digest, save
from experiments.crypto.stage76 import (
    MODEL,
    MODEL_HASH,
    preserve,
    role,
    supervise,
    latest_event,
    winner,
)

ROOT = Path("runs/stage_08")
BINARY = ROOT / "autonomous"
EOS = 31


def preflight():
    model = preserve()
    stage7 = Path("runs/stage_07_6")
    attestation = json.loads((stage7 / "one_hour_verification.json").read_text())
    short = attestation["short"]
    if (
        attestation["classification_level"] != 5
        or short["status"] != "verified"
        or short["context"] != 1
        or short["token"] != 19
        or not short["reuse_exact"]
        or short["intermediate_decryptions"] != 0
    ):
        raise ValueError("Stage 7.6 private short-context prerequisite is missing")
    encrypted = short["retained_logit_ciphertexts"]
    archive = stage7 / "prediction-short-one-hour"
    if len(encrypted) != 32 or any(
        digest(archive / name) != value for name, value in encrypted.items()
    ):
        raise ValueError("Stage 7.6 encrypted logit evidence changed")
    save(
        ROOT / "preservation.json",
        {
            "prior_fingerprints": 128,
            "stage76_retained_logits": 32,
            "stage76_short_level": 5,
            "model_sha256": MODEL_HASH,
        },
    )
    return model


def trajectory(context, budget, predict):
    if not 1 <= len(context) <= 16 or not 1 <= budget <= 3:
        raise ValueError("Expected context length 1..16 and public budget 1..3")
    context = list(context)
    finished = False
    slots = []
    for _ in range(budget):
        token = winner(predict(context))
        active = not finished
        eos = active and token == EOS
        visible = active and not eos
        emitted = token if active else EOS
        slots.append(dict(token=emitted, active=active, eos=eos, visible=visible))
        finished |= eos
        context = [*context, emitted][-16:]
    return dict(slots=slots, finished=finished)


def frozen_context():
    from experiments.crypto.stage76 import frozen_cases

    fixture = frozen_cases()["short"]
    return fixture["id"], fixture["context"]


def fixture(model, context, steps, *, use_float=True):
    integer_logits = []
    float_logits = []
    if use_float:
        from aevyx.crypto.weights import load_bundle, reference

        client = load_bundle("client")
        weights = load_bundle("original")

        def float_predict(ids):
            return reference(
                client["tokens"][ids] + client["positions"][: len(ids)], weights
            ).tolist()

    def integer_predict(ids):
        result = forward(model, embeddings(model, ids))
        integer_logits.append(result)
        if use_float:
            float_logits.append(float_predict(ids))
        return result

    data = {
        "rows": [model["tensors"]["tokens"][token] for token in context],
        "integer": trajectory(context, steps, integer_predict),
        "integer_logits": integer_logits,
    }
    if use_float:
        data["float_logits"] = float_logits
        data["float64"] = trajectory(context, steps, float_predict)
    return data


def visible_text(result):
    ids = [slot["token"] for slot in result["slots"] if slot["visible"]]
    return CharacterTokenizer().decode(ids)


def prepare(model):
    identity, context = frozen_context()
    expected = fixture(model, context, 2)
    save(
        ROOT / "trusted_reference.json",
        {
            "fixture": identity,
            "model_sha256": MODEL_HASH,
            "context": context,
            "diagnostics": expected,
        },
    )
    root = Path("runs/stage_07_6")
    previous = json.loads((root / "projection.json").read_text())["profiles"]["8"]
    baseline = json.loads((root / "prediction-short-one-hour/result.json").read_text())
    evaluation = baseline["evaluation"]
    first = baseline["total_seconds"]
    second = (
        evaluation["forward_seconds"]
        * previous["2"]["forward_seconds"]
        / previous["1"]["forward_seconds"]
    )
    second += evaluation["selection_seconds"] + evaluation["bridge_seconds"]
    save(
        ROOT / "prepared.json",
        {
            "fixture": identity,
            "trusted_context": context,
            "integer": expected["integer"],
            "float64": expected["float64"],
            "estimated_seconds": first + second,
            "estimate_only": True,
            "proposed_timeout_seconds": 10800,
            "initial_context": len(context),
            "steps": 2,
            "workload": [counts(min(16, len(context) + i)) for i in range(2)],
        },
    )
    return expected


def execute(model, timeout, approved):
    if not approved or not 1 <= timeout <= 10800:
        raise PermissionError(
            "Stage 8B requires explicit approval and a timeout at most 10800 seconds"
        )
    evidence = ROOT / "private-two-step"
    binary = BINARY.resolve(strict=True)
    evidence.mkdir(exist_ok=False)
    start = monotonic()

    def remaining():
        value = timeout - math.ceil(monotonic() - start)
        if value <= 0:
            raise RuntimeError("approved timeout")
        return value

    with tempfile.TemporaryDirectory(prefix="aevyx-stage08-") as directory:
        scratch = Path(directory)
        private, public = scratch / "private", scratch / "public"
        private.mkdir(mode=0o700)
        public.mkdir(mode=0o700)
        identity, context = frozen_context()
        prepared = json.loads((ROOT / "trusted_reference.json").read_text())
        if (prepared["fixture"], prepared["context"], prepared["model_sha256"]) != (
            identity,
            context,
            MODEL_HASH,
        ):
            raise ValueError("Trusted reference identity mismatch")
        data = prepared["diagnostics"]
        current = fixture(model, context, 2, use_float=False)
        if any(data.get(key) != value for key, value in current.items()):
            raise ValueError("Trusted integer reference mismatch")
        save(private / "expected.json", data)
        shutil.copyfile(MODEL, public / "model.json")
        if digest(public / "model.json") != MODEL_HASH:
            raise ValueError("Public model identity mismatch")
        import uuid

        config = dict(
            version=1,
            model_sha256=MODEL_HASH,
            session=uuid.uuid4().hex,
            context=len(data["rows"]),
            steps=2,
            profile="mixed",
        )
        save(public / "request.json", config)
        setup = role(binary, "setup", public, private, timeout=min(300, remaining()))
        save(
            evidence / "session.json",
            dict(
                config,
                timeout=timeout,
                threads=8,
                server_sha256=digest(public / "server.bin"),
                binary_sha256=digest(binary),
            ),
        )
        try:
            evaluation, resources = supervise(
                [str(binary), "evaluate", str(public), str(evidence.resolve())],
                public,
                evidence,
                remaining(),
                8,
            )
        except (RuntimeError, KeyboardInterrupt) as exc:
            outputs = {p.name: digest(p) for p in evidence.glob("*.bin")}
            save(
                evidence / "partial.json",
                {
                    "reason": str(exc) or "cancelled",
                    "latest_event": latest_event(evidence),
                    "encrypted_outputs": outputs,
                    "private_key_retained": False,
                },
            )
            raise
        try:
            result = role(
                binary,
                "verify",
                public,
                private,
                evidence.resolve(),
                timeout=min(300, remaining()),
            )
        except (subprocess.SubprocessError, RuntimeError, KeyboardInterrupt) as exc:
            save(
                evidence / "partial.json",
                {
                    "reason": str(exc) or "cancelled",
                    "phase": "trusted verification",
                    "completed_iterations": evaluation["completed_iterations"],
                    "private_key_retained": False,
                },
            )
            raise
    result.update(
        setup=setup,
        evaluation=evaluation,
        resources=resources,
        seconds=monotonic() - start,
        public_only=True,
    )
    result["text"] = visible_text(result["decoded"])
    save(evidence / "result.json", result)
    if not result["exact"]:
        raise ValueError("Generation verification mismatch")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", default="")
    parser.add_argument("--max-new-tokens", type=int, default=2, choices=(1, 2, 3))
    parser.add_argument("--verify-reference", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--timeout-seconds", type=int, default=0)
    parser.add_argument("--approved", action="store_true")
    args = parser.parse_args()
    model = preflight()
    if args.run:
        if args.prompt or args.max_new_tokens != 2:
            parser.error(
                "The first private run is restricted to the frozen two-token plan"
            )
        import os

        if os.name != "posix":
            parser.error(
                "Run the native experiment with the existing WSL Python environment"
            )
        print(json.dumps(execute(model, args.timeout_seconds, args.approved), indent=2))
        return
    prepare(model)
    context = CharacterTokenizer().encode(args.prompt, add_bos=True)[-16:]
    report = {
        "backend": "TFHE-rs 1.4.3",
        "precision": "Q16",
        "context": len(context),
        "generation_budget": args.max_new_tokens,
        "private_run": "not launched by status command",
    }
    if args.verify_reference:
        report.update(fixture(model, context, args.max_new_tokens))
        report.pop("rows")
        report.pop("integer_logits")
        report.pop("float_logits")
        report["integer_text"] = visible_text(report["integer"])
        report["float64_text"] = visible_text(report["float64"])
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
