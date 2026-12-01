"""Float64 and native CKKS research commands for Stage 5."""

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from time import perf_counter

import numpy as np
import yaml

from aevyx.config import ROOT
from aevyx.crypto.client import Client
from aevyx.crypto.config import Profile, load_profiles
from aevyx.crypto.diagnostics import cipher_metadata, errors
from aevyx.crypto.encrypted_model import EncryptedAevyxModel
from aevyx.crypto.evaluator import Evaluator
from aevyx.crypto.weights import embeddings, export, load_bundle, reference
from experiments.crypto.model_fixtures import CHECKPOINT, VALIDATION

RUN = ROOT / "runs/stage_05"


def profiles() -> dict:
    """Extend, without modifying, the Stage 4 profiles."""
    data = yaml.safe_load((ROOT / "configs/stage_05.yaml").read_text(encoding="utf-8"))
    return load_profiles() | {
        name: Profile(name, **(v | {"modulus": tuple(v["modulus"])}))
        for name, v in data.items()
    }


def save(name: str, data: dict) -> None:
    """Atomically record a JSON result."""
    target = RUN / f"{name}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    temp.replace(target)


def greedy(logits: np.ndarray) -> tuple[int, float]:
    """Choose among allowed outputs and return the top-two margin."""
    if logits.shape != (32,) or not np.isfinite(logits).all():
        raise ValueError("Expected 32 finite logits")
    allowed = np.r_[0:30, 31]
    scores = logits[allowed]
    best = int(allowed[scores.argmax()])
    top = np.sort(scores)[-2:]
    return best, float(top[1] - top[0])


def prepare() -> None:
    """Check both independent graphs against the frozen Float64 PyTorch model."""
    import torch
    from aevyx.checkpoint import load_checkpoint
    from aevyx.config import load_config

    manifest = export()
    model, _ = load_checkpoint(CHECKPOINT, load_config()["model"])
    model.double().eval()
    torch.set_num_threads(4)
    client, original, derived = (
        load_bundle(n) for n in ("client", "original", "evaluator")
    )
    sentences = VALIDATION.read_text(encoding="utf-8").splitlines()
    rng = np.random.default_rng(42)
    rows = []
    with torch.inference_mode():
        for t in range(1, 17):
            for mode, x in (
                ("validation", embeddings(sentences[t][: t - 1], client)),
                ("synthetic", rng.uniform(-4, 4, size=(t, 8))),
            ):
                expected = model.forward_last_embeddings(torch.from_numpy(x[None]))[
                    0
                ].numpy()
                raw = reference(x, original)
                fused = reference(x, derived, optimized=True)
                np.testing.assert_allclose(raw, expected, atol=1e-9, rtol=1e-9)
                np.testing.assert_allclose(fused, raw, atol=1e-9, rtol=1e-9)
                rows.append(
                    dict(
                        context=t,
                        fixture=mode,
                        torch_reference=errors(raw, expected),
                        optimized_reference=errors(fused, raw),
                    )
                )
    save("reference", dict(weights=manifest, rows=rows))
    fixtures = []
    main_fixtures = []
    for t in (1, 4, 8, 12, 16):
        seen = set()
        natural = []
        visited = rng.permutation(len(sentences))
        for index in visited:
            prompt = sentences[index][: t - 1].rstrip()
            x = embeddings(prompt, client)
            if len(x) != t or prompt in seen:
                continue
            seen.add(prompt)
            _, margin = greedy(reference(x, original))
            natural.append(
                dict(id=f"{t}-{index}", prompt=prompt, context=t, margin=margin)
            )
        fixtures.extend(row | {"group": "natural"} for row in natural[:2])
        main_fixtures.extend(row | {"group": "natural"} for row in natural[:34])
        if len(natural) > 2:
            fixtures.append(
                min(natural[2:], key=lambda row: row["margin"])
                | {"group": "low_margin"}
            )
        if len(natural) > 34:
            main_fixtures.append(
                min(natural[34:], key=lambda row: row["margin"])
                | {"group": "low_margin"}
            )
    save(
        "manifest",
        dict(
            seed=42,
            validation_sha256=hashlib.sha256(VALIDATION.read_bytes()).hexdigest(),
            selection="Seeded deduplicated prefixes, two per context when available plus lowest unused margin",
            fixtures=fixtures,
        ),
    )
    save(
        "main_manifest",
        dict(
            seed=42,
            validation_sha256=hashlib.sha256(VALIDATION.read_bytes()).hexdigest(),
            selection="Up to 34 seeded, deduplicated prefixes per length, plus low-margin cases",
            fixtures=main_fixtures,
        ),
    )


def prediction(server, client, x, expected):
    """Time final-output-only decryption and compare against original logits."""
    start = perf_counter()
    crypto_time = []
    packets = []
    for row in x:
        timing = {}
        carrier = np.pad(row, (0, 24))
        carrier[8] = 1.0
        packets.append(client.encrypt(carrier, timing=timing))
        crypto_time.append(timing)
    encrypted = perf_counter()
    result, trace = server.forward_last_encrypted(packets)
    evaluated = perf_counter()
    timing = {}
    output = client.decrypt(result, timing=timing)
    done = perf_counter()
    first, margin = greedy(expected)
    second, _ = greedy(output)
    error = errors(output, expected)
    return dict(
        errors=error,
        expected=first,
        actual=second,
        agree=first == second,
        margin=margin,
        sufficient_margin=margin > 2 * error["max"],
        trace=trace,
        encrypt_seconds=encrypted - start,
        encrypt_steps=crypto_time,
        evaluator_seconds=evaluated - encrypted,
        decrypt_seconds=done - evaluated,
        decrypt_steps=timing,
        total_seconds=done - start,
        input_bytes=sum(len(p.data) for p in packets),
        output_bytes=len(result.data),
    )


def run(name: str, mode: str) -> None:
    """Probe broadcasting, then progressively evaluate frozen contexts."""
    from training.metrics import peak_memory_bytes

    profile = profiles()[name]
    start = perf_counter()
    client = Client(profile)
    public = client.export_public()
    before = perf_counter()
    evaluator = Evaluator(profile, client.session, public)
    setup = dict(
        profile=asdict(profile),
        key_setup=client.setup_seconds,
        public_bytes=len(public),
        setup_seconds=perf_counter() - start,
        reconstruction_seconds=perf_counter() - before,
    )
    del public
    broadcasts = []
    y = np.array([-0.5, 0.9, 1.7, 0.0, -2.8, 3.2, -0.25, 4.0])
    for value in (1.5, -2.0, 0.0, 0.125):
        x = evaluator.load(client.encrypt([value]))
        v = evaluator.load(client.encrypt(y))
        start = perf_counter()
        output = v * x
        seconds = perf_counter() - start
        broadcasts.append(
            dict(
                scalar=value,
                before=cipher_metadata(v, evaluator.context),
                after=cipher_metadata(output, evaluator.context),
                size=output.size(),
                seconds=seconds,
                errors=errors(client.decrypt(evaluator.export(output)), y * value),
            )
        )
    save(f"broadcast/{name}", setup | {"probes": broadcasts})
    weights, original, cw = (
        load_bundle(n) for n in ("evaluator", "original", "client")
    )
    model = EncryptedAevyxModel(evaluator, weights)
    manifest = RUN / ("main_manifest.json" if mode == "main" else "manifest.json")
    source = json.loads(manifest.read_text(encoding="utf-8"))
    fixtures = sorted(source["fixtures"], key=lambda r: r["context"])
    if mode == "smoke":
        fixtures = [fixtures[0], next(r for r in fixtures if r["context"] == 16)]
    repeat_ids = (
        {
            row["id"]
            for length in (1, 4)
            for row in [next(r for r in fixtures if r["context"] == length)]
        }
        if mode != "smoke"
        else set()
    )
    for fixture in fixtures:
        target = f"affine_carrier/{mode}/{name}/{fixture['id']}"
        if (RUN / f"{target}.json").exists():
            continue
        x = embeddings(fixture["prompt"], cw)
        start = perf_counter()
        expected = reference(x, original)
        plain_seconds = perf_counter() - start
        rows = []
        result = dict(status="ok", predictions=rows)
        for _ in range(3 if fixture["id"] in repeat_ids else 1):
            try:
                rows.append(prediction(model, client, x, expected))
            except (ValueError, RuntimeError) as exc:
                result.update(
                    status="failed", error=str(exc), trace=getattr(exc, "trace", [])
                )
                break
        save(
            target,
            setup
            | result
            | dict(
                fixture=fixture,
                plaintext_seconds=plain_seconds,
                manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                peak_bytes=peak_memory_bytes(),
            ),
        )
        print(
            name, fixture["id"], result["status"], result.get("error", ""), flush=True
        )
        if result["status"] == "failed" and mode == "smoke":
            break


def main() -> None:
    """Run the preparation, smoke or resumable screening command."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "smoke", "full", "main"))
    parser.add_argument("--profile", default="extended_precision")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare()
    elif args.worker:
        run(args.profile, args.mode)
    else:
        from experiments.crypto.compare_profiles import monitor

        result = monitor(
            [
                sys.executable,
                "-m",
                "experiments.crypto.stage5",
                args.mode,
                "--profile",
                args.profile,
                "--worker",
            ],
            dict(memory_stop_gib=8, timeout_seconds=1800),
        )
        save(f"workers/{args.mode}-{args.profile}", result)
        if result["failure"]:
            raise SystemExit(result["failure"])


if __name__ == "__main__":
    main()
