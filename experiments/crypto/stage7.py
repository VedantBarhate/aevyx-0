"""Execute the secure CKKS and scheme-switching gates independently."""

import argparse
import json
import platform
from hashlib import sha256
from math import isfinite, log2
from pathlib import Path
from time import perf_counter

from aevyx.crypto.openfhe_backend.context import (
    PIN,
    backend,
    context,
    decrypt,
    switching_setup,
)


def run(
    mode,
    slots,
    alternate,
    report,
    compact,
    fixture=None,
    sharpen=False,
    *,
    ckks_override=None,
    pin=PIN,
    ring_limit=None,
    progress=None,
):
    def phase(name, call):
        if progress is not None:
            progress(name)
        print(name, flush=True)
        started = perf_counter()
        result = call()
        report.setdefault("seconds", {})[name] = perf_counter() - started
        return result

    if mode == "bootstrap":
        fhe = backend()
        budget = [3, 3]
        depth = 3 + fhe.FHECKKSRNS.GetBootstrapDepth(budget, fhe.UNIFORM_TERNARY)
        fhe, cc = phase(
            "context", lambda: context(slots, depth, False, 59, 60, flexible=True)
        )
        report.update(
            depth=depth,
            scale_bits=59,
            first_modulus_bits=60,
            ring=cc.GetRingDimension(),
        )
        cc.Enable(fhe.FHE)
        phase("bootstrap_setup", lambda: cc.EvalBootstrapSetup(budget, [0, 0], slots))
        keys = phase("ckks_keygen", cc.KeyGen)
        cc.EvalMultKeyGen(keys.secretKey)
        phase("bootstrap_keygen", lambda: cc.EvalBootstrapKeyGen(keys.secretKey, slots))
        values = [0.125, -0.25] * (slots // 2)
        plaintext = cc.MakeCKKSPackedPlaintext(values, 1, depth - 1, None, slots)
        ciphertext = cc.Encrypt(keys.publicKey, plaintext)
        refreshed = phase("bootstrap", lambda: cc.EvalBootstrap(ciphertext))

        def observed_error(value):
            actual = decrypt(cc, keys.secretKey, value, slots)
            return max(abs(x - y) for x, y in zip(actual, values))

        remaining = depth - refreshed.GetLevel() - (refreshed.GetNoiseScaleDeg() - 1)
        after_error = observed_error(refreshed)
        report.update(
            input_level=ciphertext.GetLevel(),
            output_level=refreshed.GetLevel(),
            input_remaining=depth - ciphertext.GetLevel(),
            output_remaining=remaining,
            before_error=observed_error(ciphertext),
            after_error=after_error,
        )
        return remaining > 1 and after_error < 0.01

    expected = slots - 1
    if fixture:
        records = json.loads(
            Path("runs/stage_07/manifests/logits.json").read_text(encoding="utf-8")
        )
        choices = [row for row in records if row["id"] == fixture]
        if len(choices) != 1:
            raise ValueError("Expected a unique public fixture identifier")
        row = choices[0]
        values, expected = row["logits"], row["expected"]
        if len(values) != 32 or not all(isfinite(x) and -63 <= x <= 63 for x in values):
            raise ValueError("Fixture exceeds the bounded signed switching envelope")
        report.update(
            fixture=fixture, fixture_group=row["group"], reference_margin=row["margin"]
        )
    else:
        values = [-1.0 - i / 2 for i in range(slots)]
        values[-1] = 2.75

    depth = {
        "ckks": 2,
        "switch": 3,
        "comparison": 13 if compact else 17,
        "argmax": 13 + int(log2(slots)),
    }[mode]
    if fixture:
        depth += 1
    if compact:
        scale_bits, first_bits = (32, 48) if slots == 32 else (35, 50)
    else:
        scale_bits, first_bits = 50, 60
    digits = 2 if mode == "switch" else 4 if compact and slots == 32 else 3
    if ckks_override is not None:
        depth, scale_bits, first_bits, digits = ckks_override
    report.update(
        depth=depth,
        scale_bits=scale_bits,
        first_modulus_bits=first_bits,
        hybrid_digits=digits,
    )
    fhe, cc = phase(
        "context",
        lambda: context(
            slots, depth, mode != "ckks", scale_bits, first_bits, digits=digits, pin=pin
        ),
    )
    report["ring"] = cc.GetRingDimension()
    print(f"CKKS ring dimension: {report['ring']}", flush=True)
    if ring_limit is not None and report["ring"] > ring_limit:
        raise RuntimeError(
            f"Secure native ring {report['ring']} exceeds candidate limit {ring_limit}"
        )
    keys = phase("ckks_keygen", cc.KeyGen)

    def encrypt(values):
        return cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext(values))

    def decode(ciphertext, count):
        return decrypt(cc, keys.secretKey, ciphertext, count)

    if mode == "ckks":
        cc.EvalMultKeyGen(keys.secretKey)
        values = [0.25, -1.5]
        a = encrypt(values)
        out = phase("arithmetic", lambda: cc.EvalMult(a, a))
        error = max(abs(x - y * y) for x, y in zip(decode(out, 2), values))
        report.update(
            max_error=error, ciphertext_bytes=len(fhe.Serialize(out, fhe.BINARY))
        )
        return error <= 1e-5

    lwe_key, lwe = phase(
        "fhew_setup",
        lambda: switching_setup(
            fhe, cc, slots, mode == "argmax", alternate, mode == "switch"
        ),
    )
    modulus = (1 << 25) // (2 * lwe.GetBeta())
    report.update(
        lwe_dimension=lwe.Getn(),
        lwe_q=lwe.Getq(),
        log_q_large=25,
        plaintext_modulus=modulus,
    )
    if mode == "switch":
        phase("forward_keygen", lambda: cc.EvalCKKStoFHEWKeyGen(keys, lwe_key))
        cc.EvalCKKStoFHEWPrecompute(1 / modulus)
        ciphertext = encrypt([-2.0, 4.0])
        switched = phase("forward_switch", lambda: cc.EvalCKKStoFHEW(ciphertext, 2))
        residues = [lwe.Decrypt(lwe_key, value, modulus) for value in switched]
        signed = [
            value - modulus if value >= modulus // 2 else value for value in residues
        ]
        report.update(
            residues=residues, signed=signed, input_level=ciphertext.GetLevel()
        )
        return signed == [-2, 4]
    phase("switching_keygen", lambda: cc.EvalSchemeSwitchingKeyGen(keys, lwe_key))
    phase("precompute", lambda: cc.EvalCompareSwitchPrecompute(modulus, 512))
    if mode == "comparison":
        probes = [-3.0, 7.0, -0.00423639, 0.00423639, -0.001, 0.001, -0.0001, 0.0001]
        differences = (probes * ((slots + len(probes) - 1) // len(probes)))[:slots]
        left, right = encrypt(differences), encrypt([0.0] * slots)
        out = phase(
            "compare", lambda: cc.EvalCompareSchemeSwitching(left, right, slots, slots)
        )
        result = decode(out, slots)
        errors = [abs(x - int(delta < 0)) for x, delta in zip(result, differences)]
        report.update(
            differences=differences,
            result=result,
            errors=errors,
            result_level=out.GetLevel(),
            max_error=max(errors),
        )
        return max(errors[:2]) < 0.01

    ciphertext = encrypt(values)
    selector_input = ciphertext
    if fixture:
        mask = cc.MakeCKKSPackedPlaintext([1.0] * 30 + [0.0, 1.0])
        floor = cc.MakeCKKSPackedPlaintext([0.0] * 30 + [-64.0, 0.0])
        selector_input = phase(
            "bos_mask", lambda: cc.EvalAdd(cc.EvalMult(ciphertext, mask), floor)
        )
    op = cc.EvalMaxSchemeSwitchingAlt if alternate else cc.EvalMaxSchemeSwitching
    maximum, indicator = phase(
        "argmax", lambda: op(selector_input, keys.publicKey, slots, slots)
    )
    if sharpen:
        raw = indicator

        def sharpen_indicator():
            squared = cc.EvalMult(raw, raw)
            doubled = cc.EvalAdd(raw, raw)
            factor = cc.EvalAdd(cc.EvalNegate(doubled), 3.0)
            return cc.EvalMult(squared, factor)

        indicator = phase("indicator_sharpening", sharpen_indicator)
        report["raw_indicator_level"] = raw.GetLevel()
    report["output_level"] = indicator.GetLevel()
    report["output_noise_scale_degree"] = indicator.GetNoiseScaleDeg()
    onehot = phase("verify_indicator", lambda: decode(indicator, slots))
    if not all(isfinite(x) for x in onehot):
        raise ValueError("Non-finite argmax indicator")
    try:
        max_error = phase(
            "verify_maximum", lambda: abs(decode(maximum, 1)[0] - values[expected])
        )
    except RuntimeError as exc:
        report["maximum_verification_error"] = str(exc)
        max_error = None
    if max_error is not None and not isfinite(max_error):
        raise ValueError("Non-finite argmax maximum")
    errors = [abs(x - int(i == expected)) for i, x in enumerate(onehot)]
    onehot_error = max(errors)
    sum_error = abs(sum(onehot) - 1)
    report.update(
        max_error=max_error,
        onehot=onehot,
        onehot_error=onehot_error,
        onehot_sum_error=sum_error,
        onehot_mean_error=sum(errors) / slots,
        off_target_leakage=max(abs(x) for i, x in enumerate(onehot) if i != expected),
        winner=max(range(slots), key=onehot.__getitem__),
        expected=expected,
        input_level=selector_input.GetLevel(),
        bos_indicator=onehot[30] if fixture else None,
        output_level=indicator.GetLevel(),
        ciphertext_bytes=len(fhe.Serialize(ciphertext, fhe.BINARY)),
        indicator_bytes=len(fhe.Serialize(indicator, fhe.BINARY)),
    )
    return onehot_error <= 0.01 and sum_error <= 0.01


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("ckks", "switch", "comparison", "argmax", "bootstrap")
    )
    parser.add_argument("--slots", type=int, choices=(2, 4, 8, 16, 32), default=2)
    parser.add_argument("--alternate", action="store_true")
    parser.add_argument("--compact", action="store_true")
    parser.add_argument(
        "--fixture", help="one public manifest fixture for 32-slot argmax"
    )
    parser.add_argument("--sharpen", action="store_true")
    args = parser.parse_args()
    if args.fixture and (args.mode != "argmax" or args.slots != 32):
        parser.error("--fixture requires argmax --slots 32")
    if args.sharpen and args.mode != "argmax":
        parser.error("--sharpen requires argmax")
    record = dict(
        mode=args.mode,
        slots=args.slots,
        alternate=args.alternate,
        package=PIN,
        platform=platform.platform(),
        ckks_security="HEStd_128_classic",
        fhew_security="STD128"
        if args.mode in {"switch", "comparison", "argmax"}
        else None,
    )
    start = perf_counter()
    try:
        record["passed"] = run(
            args.mode,
            args.slots,
            args.alternate,
            record,
            args.compact,
            args.fixture,
            args.sharpen,
        )
    except (RuntimeError, ImportError, AttributeError, OSError, ValueError) as exc:
        record.update(passed=False, error=f"{type(exc).__name__}: {exc}")
    finally:
        record["wall_seconds"] = perf_counter() - start
        try:
            import resource

            record["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        except ImportError:
            pass
        path = Path("runs/stage_07/native")
        path.mkdir(parents=True, exist_ok=True)
        suffix = ("-alt" if args.alternate else "") + (
            "-compact" if args.compact else ""
        )
        if args.fixture:
            suffix += "-fixture-" + sha256(args.fixture.encode()).hexdigest()[:12]
        if args.sharpen:
            suffix += "-sharp"
        (path / f"{args.mode}-{args.slots}{suffix}.json").write_text(
            json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        print(json.dumps(record, indent=2), flush=True)
    raise SystemExit(0 if record["passed"] else 1)


if __name__ == "__main__":
    main()
