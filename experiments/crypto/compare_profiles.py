"""Execute Stage 4 CKKS sections in bounded, sequential profile workers."""
import argparse
import json
import platform
import subprocess
import sys
from dataclasses import asdict
from time import perf_counter, sleep
from typing import Any

import numpy as np
import yaml

from aevyx.config import ROOT
from aevyx.crypto.client import Client
from aevyx.crypto.config import load_profiles
from aevyx.crypto.context import backend
from aevyx.crypto.diagnostics import cipher_metadata, errors
from aevyx.crypto.encrypted_ops import apply
from aevyx.crypto.evaluator import Evaluator
from experiments.crypto.model_fixtures import CHECKPOINT, CHECKPOINT_SHA, VALIDATION, VALIDATION_SHA, fixtures, sha
from experiments.crypto.packing_experiment import layouts
from experiments.crypto.process_isolation import remote_operation

RUN = ROOT / "runs/stage_04"
SECTIONS = ("keys", "arithmetic", "linear_algebra", "polynomial", "packing",
            "model_fixtures", "depth", "isolation", "benchmarks")
ACTIVATION = np.array([-12, -8, -4, -2, -1, 0, 1, 2, 4, 8, 12], dtype=np.float64)


def save(relative: str, value: dict) -> None:
    """Write compact, machine-readable experimental summaries."""
    path = RUN / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def timings(seconds: list[float]) -> dict:
    """Summarize measured durations in milliseconds."""
    x = np.asarray(seconds) * 1000
    return dict(mean_ms=float(x.mean()), median_ms=float(np.median(x)), min_ms=float(x.min()),
                max_ms=float(x.max()), std_ms=float(x.std()), p95_ms=float(np.percentile(x, 95)),
                repetitions=len(x))


def combined(values: list[np.ndarray]) -> np.ndarray:
    """Concatenate independently encrypted trial results."""
    return np.concatenate(values)


class Laboratory:
    """Keep private references on the client side of serialized operations."""

    def __init__(self, profile, protocol: dict) -> None:
        self.profile, self.protocol = profile, protocol
        self.client = Client(profile)
        start = perf_counter()
        public = self.client.export_public()
        serialized = perf_counter() - start
        start = perf_counter()
        self.evaluator = Evaluator(profile, self.client.session, public)
        reconstructed = perf_counter() - start
        self.keys = dict(
            setup_seconds=self.client.setup_seconds, serialization_seconds=serialized,
            reconstruction_seconds=reconstructed, public_bytes=len(public),
            without_galois_bytes=len(self.client.export_public(galois=False)),
            without_relin_bytes=len(self.client.export_public(relin=False)),
            public_key_only_bytes=len(self.client.export_public(galois=False, relin=False)),
            client_has_secret=self.client.context.has_secret_key(),
            evaluator_has_secret=self.evaluator.context.has_secret_key(),
            public_key=self.evaluator.context.has_public_key(),
            galois_keys=self.evaluator.context.has_galois_keys(),
            relin_keys=self.evaluator.context.has_relin_keys(),
            auto_relin=self.evaluator.context.auto_relin, auto_rescale=self.evaluator.context.auto_rescale,
            auto_mod_switch=self.evaluator.context.auto_mod_switch,
            security="Native parameter match plus explicit SEALContext TC128 validation",
        )
        test = self.evaluator.load(self.client.encrypt([1.]))
        try:
            test.decrypt()
        except (ValueError, RuntimeError) as exc:
            self.keys["evaluator_decryption_rejected"] = str(exc)
        else:
            raise RuntimeError("Public-only evaluator unexpectedly decrypted")
        encrypted = backend().ckks_vector(self.evaluator.context, [2.])
        self.keys["public_encryption_max_error"] = errors(
            self.client.decrypt(self.evaluator.export(encrypted)), np.array([2.]))["max"]

    def trial(self, name: str, x: np.ndarray, expected: np.ndarray, other: Any = None,
              *, encrypted_other: bool = False, repetitions: int | None = None) -> dict:
        """Repeat independent encrypted operations with client-side references."""
        durations = {k: [] for k in ("encrypt", "input_serialize", "load", "evaluate", "serialize",
                                      "result_deserialize", "decrypt")}
        values = []
        expected = np.atleast_1d(expected)
        repeat = repetitions or self.protocol["repetitions"]
        row = dict(operation=name, input=len(x), output=expected.size)
        try:
            for index in range(self.protocol["warmup"] + repeat):
                first_time, second_time, result_time = {}, {}, {}
                packet = self.client.encrypt(x, timing=first_time)
                second = self.client.encrypt(other, timing=second_time) if encrypted_other else None
                encrypted_at = perf_counter()
                vector = self.evaluator.load(packet)
                argument = self.evaluator.load(second) if second else other
                loaded = perf_counter()
                initial = cipher_metadata(vector, self.evaluator.context)
                start_op = perf_counter()
                result = apply(name, vector, argument)
                evaluated = perf_counter()
                end = cipher_metadata(result, self.evaluator.context)
                start_serialization = perf_counter()
                response = self.evaluator.export(result)
                exported = perf_counter()
                output = self.client.decrypt(response, timing=result_time)
                if index >= self.protocol["warmup"]:
                    values.append(output)
                    for key, interval in zip(durations, (
                            first_time["encrypt"] + second_time.get("encrypt", 0.),
                            first_time["serialize"] + second_time.get("serialize", 0.),
                            loaded-encrypted_at, evaluated-start_op, exported-start_serialization,
                            result_time["deserialize"], result_time["decrypt"]), strict=True):
                        durations[key].append(interval)
            return dict(**row, status="ok", errors=errors(combined(values), np.tile(expected, repeat)),
                        timing={key: timings(xs) for key, xs in durations.items()},
                        initial=initial, final=end, consumed_moduli=initial["moduli"]-end["moduli"],
                        input_bytes=len(packet.data), output_bytes=len(response.data),
                        max_input_magnitude=float(np.abs(x).max()))
        except (ValueError, RuntimeError, TypeError) as exc:
            return dict(**row, status="failed", error=f"{type(exc).__name__}: {exc}",
                        completed_repetitions=len(values))

    def arithmetic(self, length: int, *, benchmark: bool = False) -> list[dict]:
        """Run a fixed arithmetic fixture at a selected logical length."""
        x = np.resize([2., -3., 4., .5, 0., 1e-4, -16.], length)
        y = np.resize([1.5, 2., -1., 4., -0.5, .125, 12.], length)
        cheap = {"roundtrip", "add", "subtract", "add_plain"}
        return [self.trial(name, x, target, other, encrypted_other=cipher,
                           repetitions=self.protocol["cheap_repetitions"] if benchmark and name in cheap else None)
                for name, target, other, cipher in (
                    ("roundtrip", x, None, False), ("add", x+y, y, True),
                    ("subtract", x-y, y, True), ("add_plain", x+y, y, False),
                    ("mul_plain", x*y, y, False), ("multiply", x*y, y, True),
                    ("square", x*x, None, False), ("mul_plain", x*.125, .125, False),
                )]

    def linear(self, length: int) -> list[dict]:
        """Evaluate contraction, widening and reductions using public constants."""
        rng = np.random.default_rng(self.protocol["seed"] + length)
        x, y = rng.uniform(-3, 3, (2, length))
        width = 8 if length > 8 else length * 2
        w, b = rng.normal(size=(length, width)), rng.normal(size=width)
        w[0, 0] = 0
        return [self.trial(name, x, target, other, encrypted_other=cipher)
                for name, target, other, cipher in (
                    ("dot", x@y, y, True), ("dot_plain", x@y, y, False),
                    ("sum", x.sum(), None, False), ("matrix", x@w, w, False),
                    ("affine", x@w+b, (w, b), False),
                )]

    def polynomial(self) -> list[dict]:
        """Compare algebraically equivalent ciphertext-only strategies."""
        return [dict(self.trial(name, ACTIVATION, ACTIVATION+.125*ACTIVATION**2),
                     ciphertext_multiplies=1, plaintext_multiplies=1)
                for name in ("polynomial", "factored")]

    def model_cases(self, cases: list[dict]) -> list[dict]:
        """Evaluate each trained projection independently."""
        rows = []
        for case in cases:
            x = case["x"]
            if case["name"] == "polynomial":
                row = self.trial("polynomial", x, x+.125*x**2)
            else:
                w, b = case["w"], case["b"]
                row = self.trial("affine", x, x@w+b, (w, b))
            rows.append(dict(**row, layer=case["name"], fixture=case["fixture"], context=case["context"]))
        return rows

    def packing(self, matrix: np.ndarray) -> dict:
        """Measure payload and operations supported within each packed vector."""
        result = {}
        for name, vectors in layouts(matrix).items():
            start = perf_counter()
            packets = [self.client.encrypt(vector) for vector in vectors]
            encryption = perf_counter() - start
            actual = np.stack([self.client.decrypt(packet) for packet in packets])
            x = vectors[0]
            indices = np.arange(len(x))
            w = np.stack([(-1.)**indices, np.cos(indices)], axis=1)
            result[name] = dict(logical_values=int(vectors.size), ciphertext_count=len(packets),
                                vector_length=len(x), physical_slots=self.profile.degree//2,
                                serialized_bytes=sum(len(v.data) for v in packets), encryption_seconds=encryption,
                                roundtrip_errors=errors(actual, vectors),
                                operations=[self.trial("add_plain", x, x+1., 1.),
                                            self.trial("dot", x, x@x, x, encrypted_other=True),
                                            self.trial("matrix", x, x@w, w)])
        return result

    def depth(self) -> dict:
        """Probe chain limits with bounded values and separately tested residuals."""
        x = np.array([.95, .97, .99, 1.])
        chains = {
            "square": ["square"] * 12, "plain": ["mul_plain"] * 12,
            "alternating": ["multiply", "mul_plain"] * 6,
            "residual": ["mul_plain", "residual"],
            "dot_then_multiply": ["dot", "mul_plain"],
            "projection_then_polynomial": ["matrix", "polynomial"],
            "polynomial_then_projection": ["polynomial", "matrix"],
        }
        result = {}
        for name, steps in chains.items():
            original = self.evaluator.load(self.client.encrypt(x))
            value, expected = original, x.copy()
            rows = [dict(operation="initial", **cipher_metadata(value, self.evaluator.context))]
            for operation in steps:
                try:
                    start = perf_counter()
                    if operation == "residual":
                        value, expected = apply("add", value, original), expected+x
                    elif operation == "matrix":
                        w = np.eye(4)*.5 + np.ones((4, 4))*.03
                        value, expected = apply(operation, value, w), expected@w
                    elif operation == "dot":
                        value, expected = apply(operation, value, original), np.array([expected@x])
                    elif operation == "polynomial":
                        value, expected = apply(operation, value), expected+.125*expected**2
                    elif operation == "multiply":
                        value, expected = apply(operation, value, original), expected*x
                    elif operation == "mul_plain":
                        value, expected = apply(operation, value, .95), expected*.95
                    else:
                        value, expected = apply(operation, value), expected**2
                    elapsed = perf_counter()-start
                    actual = self.client.decrypt(self.evaluator.export(value))
                    rows.append(dict(operation=operation, **cipher_metadata(value, self.evaluator.context),
                                     seconds=elapsed, errors=errors(actual, expected)))
                except (ValueError, RuntimeError, TypeError) as exc:
                    rows.append(dict(operation=operation, error=f"{type(exc).__name__}: {exc}"))
                    break
            result[name] = rows
        return result

    def isolation(self) -> dict:
        """Send only public material and ciphertext to a separately spawned evaluator."""
        x = ACTIVATION
        packet = self.client.encrypt(x)
        random_ciphertext = self.client.encrypt(x).data != packet.data
        public = self.client.export_public()
        start = perf_counter()
        result, worker = remote_operation(public, packet, "polynomial")
        return dict(worker, independent_ciphertexts_differ=random_ciphertext,
                    launch_ipc_seconds=perf_counter()-start,
                    errors=errors(self.client.decrypt(result), x+.125*x*x),
                    output_bytes=len(result.data))


def worker(name: str, section: str, smoke: bool) -> None:
    """Use one private/public session pair per worker."""
    from training.metrics import peak_memory_bytes

    protocol = yaml.safe_load((ROOT/"configs/stage_04.yaml").read_text(encoding="utf-8"))
    if smoke:
        protocol = protocol | {"repetitions": 1, "warmup": 0}
    profile = load_profiles()[name]
    lab = Laboratory(profile, protocol)
    common = dict(profile=asdict(profile), slots=profile.degree//2, platform=platform.platform(),
                  processor=platform.processor(), python=platform.python_version(),
                  tenseal=backend().__version__, numpy=np.__version__, protocol=protocol,
                  checkpoint_sha256=CHECKPOINT_SHA, validation_sha256=VALIDATION_SHA)
    sections = (("keys", "arithmetic", "linear_algebra", "polynomial", "isolation") if smoke
                else SECTIONS) if section == "all" else (section,)
    if "packing" in sections or "model_fixtures" in sections:
        cases, matrix, provenance = fixtures(protocol["contexts"], protocol["seed"])
    for item in sections:
        print(f"{name} {item}", flush=True)
        if item == "keys":
            data = lab.keys
        elif item == "arithmetic":
            data = {"operations": lab.arithmetic(8)}
            save(f"{'smoke/' if smoke else ''}roundtrip/{name}.json",
                 common | {"operation": data["operations"][0]})
        elif item == "linear_algebra":
            data = {"operations": lab.linear(8)}
        elif item == "polynomial":
            data = {"operations": lab.polynomial()}
        elif item == "packing":
            data = {"layouts": lab.packing(matrix), "provenance": provenance}
        elif item == "model_fixtures":
            data = {"operations": lab.model_cases(cases), "provenance": provenance}
        elif item == "depth":
            data = {"chains": lab.depth()}
        elif item == "isolation":
            data = lab.isolation()
        else:
            data = {"operations": [row for length in protocol["lengths"]
                                   for row in (*lab.arithmetic(length, benchmark=True), *lab.linear(length))]}
        save(f"{'smoke/' if smoke else ''}{item}/{name}.json",
             common | data | {"peak_bytes": peak_memory_bytes()})
    if smoke:
        for item in ("arithmetic", "linear_algebra", "polynomial"):
            if item not in sections:
                continue
            rows = json.loads((RUN/f"smoke/{item}/{name}.json").read_text())["operations"]
            if any(row["status"] != "ok" or row["errors"]["nonfinite"] or
                   row["errors"]["mean"] > protocol["mean_error_target"] or
                   row["errors"]["max"] > protocol["max_error_target"] for row in rows):
                raise RuntimeError(f"Smoke verification failed in {item}")
        if "isolation" in sections:
            result = json.loads((RUN/f"smoke/isolation/{name}.json").read_text())
            if (result["has_secret_key"] or not result["independent_ciphertexts_differ"]
                    or result["errors"]["nonfinite"]
                    or result["errors"]["max"] > protocol["max_error_target"]):
                raise RuntimeError("Smoke verification failed at the evaluator process boundary")


def monitor(command: list[str], protocol: dict) -> dict:
    """Bound workers by time and, when available, sampled resident memory."""
    try:
        import psutil
    except ImportError:
        psutil = None
    start = perf_counter()
    peak = 0
    cpu_seconds = 0.
    reason = None
    with subprocess.Popen(command) as process:
        meter = psutil.Process(process.pid) if psutil else None
        while process.poll() is None:
            if meter:
                try:
                    peak = max(peak, meter.memory_info().rss)
                    measured = meter.cpu_times()
                    cpu_seconds = max(cpu_seconds, measured.user + measured.system)
                except psutil.NoSuchProcess:
                    break
            if peak > protocol["memory_stop_gib"] * 1024**3 or (
                perf_counter()-start > protocol["timeout_seconds"]
            ):
                reason = "memory stop threshold" if peak > protocol["memory_stop_gib"]*1024**3 else "timeout"
                process.kill()
                break
            sleep(.2)
        status = process.wait()
    return dict(exit_code=status, failure=reason or (f"worker exit {status}" if status else None),
                sampled_peak_bytes=peak or None, sampled_cpu_seconds=cpu_seconds if psutil else None,
                seconds=perf_counter()-start)


def main(argv: list[str] | None = None) -> None:
    """Run one section or the smoke/full experiment matrix."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--section", choices=("all", *SECTIONS), default="all")
    parser.add_argument("--profile", choices=tuple(load_profiles()))
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    backend()
    if sha(CHECKPOINT) != CHECKPOINT_SHA or sha(VALIDATION) != VALIDATION_SHA:
        raise SystemExit("Research artifact hash mismatch")
    if args.worker:
        worker(args.profile, args.section, args.smoke)
        return
    protocol = yaml.safe_load((ROOT/"configs/stage_04.yaml").read_text(encoding="utf-8"))
    profiles = [args.profile] if args.profile else (["basic"] if args.smoke else list(load_profiles()))
    results = {}
    for name in profiles:
        command = [sys.executable, "-m", "experiments.crypto.compare_profiles", "--worker",
                   "--profile", name, "--section", args.section]
        if args.smoke:
            command.append("--smoke")
        results[name] = monitor(command, protocol)
    save(f"{'smoke/' if args.smoke else ''}profiles/{args.section}.json", {"workers": results})
    if any(row["failure"] for row in results.values()):
        raise SystemExit("Stage 4 workers incomplete. See the profile summary and worker stderr.")


if __name__ == "__main__":
    main()
