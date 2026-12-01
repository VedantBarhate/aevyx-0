"""Resumable public-fixture studies for client-assisted generation."""

import argparse
import hashlib
import json
from dataclasses import replace
from time import perf_counter

import numpy as np
import yaml

from aevyx.config import ROOT
from aevyx.crypto.client import Client
from aevyx.crypto.generation import generate, plaintext, selector
from aevyx.crypto.generation_state import GenerationState
from aevyx.crypto.protocol import Session
from aevyx.crypto.weights import DIRECTORY, load_bundle, reference
from experiments.crypto.stage5 import greedy, profiles

RUN = ROOT / "runs/stage_06"


def save(name: str, value: dict) -> None:
    """Publish a completed public experiment atomically."""
    path = RUN / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def settings() -> dict:
    """Read client defaults and reject configuration that breaks the baseline."""
    config = yaml.safe_load(
        (ROOT / "configs/stage_06.yaml").read_text(encoding="utf-8")
    )
    if config["max_context_length"] != 16 or any(
        config[name] is not True
        for name in (
            "stop_on_eos",
            "exclude_bos",
            "reuse_public_context",
            "fresh_context_encryption",
        )
    ):
        raise ValueError(
            "Stage 6 requires frozen context, fresh inputs and EOS stopping"
        )
    return config


def bundles(verify: bool):
    """Open only the archives used by the client."""
    manifest = json.loads((DIRECTORY / "manifest.json").read_text(encoding="utf-8"))
    return manifest, load_bundle("client"), load_bundle("original") if verify else None


def prepare() -> list[dict]:
    """Freeze the declared public cases using a deterministic natural EOS search."""
    path = RUN / "manifests/public.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["cases"]
    _, weights, decoder = bundles(True)
    validation = ROOT / "data/processed/validation.txt"
    seen = set()
    eos = None
    checked = 0
    for line in validation.read_text(encoding="utf-8").splitlines():
        for prefix in (line, *[line[:n].rstrip() for n in range(1, len(line))]):
            if prefix in seen:
                continue
            seen.add(prefix)
            state = GenerationState.start(prefix, 1)
            checked += 1
            if greedy(reference(state.embed(weights), decoder))[0] == 31:
                eos = prefix
                break
        if eos is not None:
            break
    if eos is None:
        raise RuntimeError("Natural EOS was absent in the validation-prefix search")
    prior = json.loads(
        (ROOT / "runs/stage_05/manifest.json").read_text(encoding="utf-8")
    )["fixtures"]
    near = min(prior, key=lambda x: x["margin"])
    cases = [
        dict(id="empty", prompt="", budget=3),
        dict(id="cat", prompt="the cat", budget=3),
        dict(id="slide", prompt="the girl reads", budget=4),
        dict(id="full", prompt="the sun rises in the", budget=5),
        dict(id="eos", prompt=eos, budget=3),
        dict(id="low-margin", prompt=near["prompt"], budget=1),
    ]
    save(
        "manifests/public",
        dict(
            cases=cases,
            eos_search="Validation file order, full line then increasing prefixes",
            candidates_checked=checked,
            validation_sha256=hashlib.sha256(validation.read_bytes()).hexdigest(),
        ),
    )
    return cases


def extended_cases() -> list[dict]:
    """Freeze a separate key-session fixture for the extended workload."""
    path = RUN / "manifests/extended.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["cases"]
    cases = [dict(id="a-dog", prompt="a dog", budget=4)]
    save("manifests/extended", {"cases": cases})
    return cases


def execute(
    cases,
    *,
    threads=2,
    profile="extended_precision",
    verify=True,
    strategy="greedy",
    temperature=1.0,
    top_k=None,
    top_p=None,
    seed=42,
    timeout=180.0,
    emit=None,
    progress=None,
    output=None,
):
    """Run one client/evaluator session with independent public or private trajectories."""
    if not np.isfinite(timeout) or timeout <= 0:
        raise ValueError("Timeout must be positive and finite")
    pending = [
        (case, GenerationState.start(case["prompt"], case["budget"])) for case in cases
    ]
    selector(strategy, temperature, top_k, top_p, seed)
    manifest, weights, decoder = bundles(verify)
    started = perf_counter()
    client = Client(replace(profiles()[profile], threads=threads))
    results = []
    with Session(client, manifest["files"]["evaluator"], timeout=timeout) as session:
        setup_seconds = perf_counter() - started
        common = dict(
            profile=profile,
            threads=threads,
            setup=session.setup,
            key_setup=client.setup_seconds,
            setup_seconds=setup_seconds,
            session=client.session,
            model=manifest["checkpoint"],
            weight_identities=manifest["files"],
            policy=dict(
                strategy=strategy,
                temperature=temperature,
                top_k=top_k,
                top_p=top_p,
                seed=seed,
                verify_reference=verify,
            ),
            initializations=1,
            public_transmissions=1,
        )
        for case, state in pending:
            case_started = perf_counter()
            expect = (
                plaintext(
                    state.prompt,
                    state.budget,
                    weights,
                    decoder,
                    selector(strategy, temperature, top_k, top_p, seed),
                )
                if verify
                else None
            )
            first = len(session.receipts)
            gen = generate(
                state,
                weights,
                client,
                session,
                choose=selector(strategy, temperature, top_k, top_p, seed),
                decoder=decoder,
                expected=expect,
                emit=emit,
                progress=progress,
            )
            receipts = session.receipts[first:]
            for step, receipt in zip(gen["steps"], receipts):
                step["ipc"] = receipt
            record = (
                common
                | gen
                | dict(
                    id=case["id"],
                    total_seconds=setup_seconds + (perf_counter() - case_started),
                    worker_pid=session.setup["pid"],
                    peak=dict(session.peak),
                    memory_sample=dict(session.memory_samples),
                    total_wire_bytes=session.tx.count + session.rx.count,
                    session_closed=False,
                )
            )
            results.append(record)
            if output:
                save(f"{output}/{case['id']}", record)
                print(
                    f"{case['id']}: {gen['continuation']!r}, {gen['stop_reason']}, {gen['tokens']} tokens",
                    flush=True,
                )
            if not gen["complete"]:
                break
    for row in results:
        row["session_closed"] = session.process.poll() is not None
        row["worker_exit_code"] = session.process.returncode
        if output:
            save(f"{output}/{row['id']}", row)
    return results


def main(argv=None):
    """Run the baseline public study or matched native-thread candidates."""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true")
    mode.add_argument("--thread-study", action="store_true")
    mode.add_argument("--extended", action="store_true")
    parser.add_argument("--threads", type=int, choices=(1, 2, 4), default=2)
    args = parser.parse_args(argv)
    cases = prepare()
    if args.smoke or args.thread_study:
        cases = cases[:1]
    folder = (
        f"threads/{args.threads}"
        if args.thread_study
        else ("smoke" if args.smoke else "generation")
    )
    if args.extended:
        cases = extended_cases()
        folder = "extended"
    pending = [
        c
        for c in cases
        if not (RUN / f"{folder}/{c['id']}.json").exists()
        or not json.loads(
            (RUN / f"{folder}/{c['id']}.json").read_text(encoding="utf-8")
        )["complete"]
    ]
    if pending:
        results = execute(pending, threads=args.threads, output=folder)
        if not all(row["complete"] for row in results):
            raise SystemExit(
                "Generation interrupted. See the saved public fixture results."
            )


if __name__ == "__main__":
    main()
