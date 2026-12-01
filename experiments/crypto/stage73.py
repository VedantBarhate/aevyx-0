"""Guarded OpenFHE integer tournament and direct switching feasibility."""

import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path
from time import monotonic

from aevyx.crypto.integer_selection import ELIGIBLE, bits, decode, quantize, tournament
from aevyx.crypto.openfhe_backend.context import backend, context, switching_setup
from experiments.crypto.openfhe_recovery import invoke, mark

ROOT = Path("runs/stage_07_3")
PIN = "1.6.1.0.24.4"


def save(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def selector(folder):
    fhe = backend(PIN)
    mark(folder, "integer-context")
    cc = fhe.BinFHEContext()
    cc.GenerateBinFHEContext(fhe.STD128)
    secret = cc.KeyGen()
    mark(folder, "integer-bootstrap-keygen")
    started = monotonic()
    cc.BTKeyGen(secret)
    setup = monotonic() - started
    key_path = folder / "evaluation.bin"
    mark(folder, "integer-key-size")
    if not fhe.SerializeToFile(str(key_path), cc.GetBTKey(), fhe.BINARY):
        raise RuntimeError("Cannot serialize BinFHE evaluation key")
    key_size = key_path.stat().st_size
    key_path.unlink()
    ops = Counter()

    def gate(name, a, b):
        ops[name] += 1
        return cc.EvalBinGate(getattr(fhe, name), a, b)

    def negate(a):
        ops["NOT"] += 1
        return cc.EvalNOT(a)

    def encrypt(word):
        return [cc.Encrypt(secret, value) for value in word]

    def decrypt(word, signed=False):
        return decode([cc.Decrypt(secret, x) for x in word], signed=signed)

    report = dict(
        package=PIN,
        security="STD128",
        lattice_dimension=cc.Getn(),
        ciphertext_modulus=cc.Getq(),
        setup_seconds=setup,
        evaluation_key_bytes=key_size,
        api=[
            n
            for n in (
                "EvalSign",
                "EvalDecomp",
                "EvalBinGate",
                "EvalNOT",
                "EvalFloor",
                "EvalFunc",
                "BTKeyLoad",
            )
            if hasattr(cc, n)
        ],
        cases=[],
    )
    path = ROOT / "discrete_selector" / "native.json"
    manifest = json.loads(Path("runs/stage_07/manifests/logits.json").read_text())
    eos = next(
        row for row in manifest if row["group"] == "natural" and row["expected"] == 31
    )
    for count in (2, 4, 8, 16, 31):
        mark(folder, f"encrypt-{count}")
        if count == 31:
            ids = ELIGIBLE
            scores = [quantize(eos["logits"][i], 32, 16) for i in ids]
        else:
            ids = tuple(range(count))
            # Tie for the maximum across the two bracket halves, with negative inputs.
            scores = [18 if i in (count // 2 - 1, count - 1) else -i - 1 for i in ids]
        width = 32 if count == 31 else 8
        expected = max(zip(ids, scores), key=lambda row: (row[1], -row[0]))
        args = [
            (encrypt(bits(score, width)), encrypt(bits(i, 5)))
            for i, score in zip(ids, scores)
        ]
        zero = encrypt([0])[0]
        mark(folder, f"tournament-{count}")
        ops.clear()
        now = monotonic()
        output_score, output_id = tournament(args, gate, negate, zero)
        seconds = monotonic() - now
        mark(folder, f"verify-{count}")
        actual = (decrypt(output_id), decrypt(output_score, signed=True))
        ct_path = folder / "output.bin"
        fhe.SerializeToFile(str(ct_path), output_id[0], fhe.BINARY)
        row = dict(
            candidates=count,
            width=width,
            fixture=eos["id"] if count == 31 else "synthetic-tie",
            original=eos["expected"] if count == 31 else expected[0],
            expected_id=expected[0],
            expected_score=expected[1],
            actual_id=actual[0],
            actual_score=actual[1],
            encrypted_id_bytes=5 * ct_path.stat().st_size,
            seconds=seconds,
            gates=dict(ops),
            passed=actual == expected,
        )
        report["cases"].append(row)
        save(path, report)
        if not row["passed"]:
            return


def conversion(folder):
    report = dict(package=PIN, security=["HEStd_128_classic", "STD128"], cases=[])
    path = ROOT / "conversion" / "native.json"
    for q, scale in ((25, 1024), (26, 1024), (26, 65536)):
        mark(folder, f"conversion-{q}-{scale}")
        now = monotonic()
        try:
            fhe, cc = context(4, 3, True, 50, 60, digits=2, pin=PIN)
            key = cc.KeyGen()
            lwe_key, lwe = switching_setup(fhe, cc, 4, False, False, True, log_q=q)
            modulus = (1 << q) // (2 * lwe.GetBeta())
            cc.EvalCKKStoFHEWKeyGen(key, lwe_key)
            cc.EvalCKKStoFHEWPrecompute(scale / modulus)
            values = [-0.00423639, 0.00423639, -54.366161, 42.243660]
            ct = cc.Encrypt(key.publicKey, cc.MakeCKKSPackedPlaintext(values))
            ct_out = cc.EvalCKKStoFHEW(ct, 4)
            # Trusted final diagnostic on the independently converted values.
            residues = [lwe.Decrypt(lwe_key, c, modulus) for c in ct_out]
            actual = [v - modulus if v >= modulus // 2 else v for v in residues]
            expected = [round(scale * x) for x in values]
            row = dict(
                log_q=q,
                scale=scale,
                modulus=modulus,
                ring=cc.GetRingDimension(),
                lwe_dimension=lwe.Getn(),
                input_level=ct.GetLevel(),
                values=values,
                expected=expected,
                actual=actual,
                overflow=[not -modulus // 2 <= x < modulus // 2 for x in expected],
                decoded_max_error=max(
                    abs(a / scale - b) for a, b in zip(actual, values)
                ),
                exact=sum(a == b for a, b in zip(actual, expected)),
            )
        except (RuntimeError, ValueError, AttributeError, TypeError) as exc:
            row = dict(log_q=q, scale=scale, error=str(exc))
        row["seconds"] = monotonic() - now
        report["cases"].append(row)
        save(path, report)


def decomposition(folder, *, full=False, arbitrary=False):
    """Decompose switched residues homomorphically and verify digits afterward."""
    report = dict(
        package=PIN, security=["HEStd_128_classic", "STD128"], log_q=26, scale=1024
    )
    slots = 32 if full else 4
    tokens = ELIGIBLE if full else tuple(range(4))
    report["arbitrary_function_mode"] = arbitrary
    location = "hybrid_fixture" if full else "decomposition"
    if arbitrary:
        location = "decomposition_arbitrary"
    values = [-0.00423639, 15.5 / 1024, -54.366161, 42.243660]
    if full:
        manifest = json.loads(Path("runs/stage_07/manifests/logits.json").read_text())
        fixture = next(row for row in manifest if row["id"] == "manifests/eos/0")
        report["fixture"] = fixture["id"]
        values = fixture["logits"]
    try:
        mark(folder, "decomposition-context")
        fhe, cc = context(slots, 3, True, 50, 60, digits=2, pin=PIN)
        keys = cc.KeyGen()
        secret, lwe = switching_setup(
            fhe, cc, slots, False, False, True, log_q=26, arbitrary=arbitrary
        )
        p = (1 << 26) // (2 * lwe.GetBeta())
        radix = lwe.GetMaxPlaintextSpace()
        report.update(
            modulus=p, radix=radix, ring=cc.GetRingDimension(), lwe_dimension=lwe.Getn()
        )
        mark(folder, "decomposition-keys")
        cc.EvalCKKStoFHEWKeyGen(keys, secret)
        lwe.BTKeyGen(secret)
        cc.EvalCKKStoFHEWPrecompute(1024 / p)
        input_ct = cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext(values))
        switched = cc.EvalCKKStoFHEW(input_ct, slots)
        mark(folder, "eval-decomposition")
        start = monotonic()
        digits = [lwe.EvalDecomp(ct) for ct in switched]
        report["decomposition_seconds"] = monotonic() - start
        # The LUT maps each native digit to p/4 times a bit so the target
        # phase represents a Boolean at modulus 4 without decryption.
        output = None
        try:
            mark(folder, "digit-to-boolean")
            candidates = []
            zero = lwe.Encrypt(secret, 0)

            def gate(name, a, b):
                return lwe.EvalBinGate(getattr(fhe, name), a, b)

            for token in tokens:
                word = digits[token]
                moduli = [radix] * (len(word) - 1) + [p // radix ** (len(word) - 1)]
                score = []
                for digit, m in zip(word, moduli):
                    if m < 4 or m & (m - 1):
                        raise ValueError(
                            "Digit modulus cannot represent the required Boolean phase"
                        )
                    for index in range(m.bit_length() - 1):
                        table = lwe.GenerateLUTviaFunction(
                            lambda x, modulus: ((int(x) >> index) & 1)
                            * (int(modulus) // 4),
                            m,
                        )
                        score.append(lwe.EvalFunc(digit, table))
                candidates.append(
                    (score, [lwe.Encrypt(secret, b) for b in bits(token, 5)])
                )
            mark(folder, "hybrid-small-tournament")
            output = tournament(candidates, gate, lwe.EvalNOT, zero)
        except (RuntimeError, ValueError, AttributeError, TypeError) as exc:
            report["digit_to_boolean_error"] = str(exc)
        rows = []
        for real, word, ct in zip(values, digits, switched):
            moduli = [radix] * (len(word) - 1) + [p // (radix ** (len(word) - 1))]
            decoded = [lwe.Decrypt(secret, digit, m) for digit, m in zip(word, moduli)]
            value = sum(x * (radix**i) for i, x in enumerate(decoded))
            raw = lwe.Decrypt(secret, ct, p)
            expected = round(real * 1024) % p
            rows.append(
                dict(
                    input=real,
                    digits=decoded,
                    digit_moduli=moduli,
                    reconstructed=value,
                    switched=raw,
                    expected=expected,
                    reconstruction_correct=value == raw,
                    original_correct=value == expected,
                )
            )
        if output is not None:
            score, identity = output
            result = (
                decode([lwe.Decrypt(secret, bit, 4) for bit in identity]),
                decode([lwe.Decrypt(secret, bit, 4) for bit in score], signed=True),
            )
            expected = max(tokens, key=lambda i: (round(values[i] * 1024), -i))
            report["hybrid"] = dict(
                actual=result,
                expected=(expected, round(values[expected] * 1024)),
                passed=result == (expected, round(values[expected] * 1024)),
            )
        report["rows"] = rows
        report["completed"] = True
    except (RuntimeError, ValueError, AttributeError, TypeError) as exc:
        report.update(completed=False, error=str(exc))
    save(ROOT / location / "native.json", report)


def fixture_conversion(folder):
    """Measure switched logits on all 31 natural cases without re-encrypting outputs."""
    report = dict(package=PIN, security=["HEStd_128_classic", "STD128"], rows=[])
    path = ROOT / "fixture_conversion" / "native.json"
    try:
        mark(folder, "fixture-forward-setup")
        fhe, cc = context(32, 3, True, 50, 60, digits=2, pin=PIN)
        keys = cc.KeyGen()
        secret, lwe = switching_setup(fhe, cc, 32, False, False, True, log_q=26)
        modulus = (1 << 26) // (2 * lwe.GetBeta())
        report.update(modulus=modulus, scale=1024, ring=cc.GetRingDimension())
        cc.EvalCKKStoFHEWKeyGen(keys, secret)
        cc.EvalCKKStoFHEWPrecompute(1024 / modulus)
        manifest = json.loads(Path("runs/stage_07/manifests/logits.json").read_text())
        for fixture in manifest:
            if fixture["group"] != "natural":
                continue
            mark(folder, "fixture-forward-" + str(len(report["rows"])))
            now = monotonic()
            values = fixture["logits"]
            ciphertext = cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext(values))
            switched = cc.EvalCKKStoFHEW(ciphertext, 32)
            actual = [lwe.Decrypt(secret, ct, modulus) for ct in switched]
            signed = [v - modulus if v >= modulus // 2 else v for v in actual]
            reference = [round(v * 1024) for v in values]
            winner = max(ELIGIBLE, key=lambda i: (signed[i], -i))
            rounded = max(ELIGIBLE, key=lambda i: (reference[i], -i))
            report["rows"].append(
                dict(
                    fixture=fixture["id"],
                    float64=fixture["expected"],
                    fixed_point=rounded,
                    converted_diagnostic=winner,
                    seconds=monotonic() - now,
                    overflow=any(
                        not -modulus // 2 <= v < modulus // 2 for v in reference
                    ),
                    max_code_error=max(abs(a - b) for a, b in zip(signed, reference)),
                    max_real_error=max(
                        abs(a / 1024 - b) for a, b in zip(signed, values)
                    ),
                )
            )
            save(path, report)
        report["completed"] = True
    except (RuntimeError, ValueError, AttributeError, TypeError) as exc:
        report.update(completed=False, error=str(exc))
    save(path, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        choices=(
            "selector",
            "conversion",
            "decomposition",
            "decomposition_arbitrary",
            "fixture_conversion",
            "hybrid_fixture",
        ),
    )
    parser.add_argument("--child", type=Path)
    args = parser.parse_args()
    if args.child:
        {
            "selector": selector,
            "conversion": conversion,
            "decomposition": decomposition,
            "decomposition_arbitrary": lambda folder: decomposition(
                folder, arbitrary=True
            ),
            "hybrid_fixture": lambda folder: decomposition(folder, full=True),
            "fixture_conversion": fixture_conversion,
        }[args.mode](args.child)
        return
    root = ROOT / ("discrete_selector" if args.mode == "selector" else args.mode)
    root.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="aevyx-stage73-") as temp:
            command = [
                sys.executable,
                "-m",
                "experiments.crypto.stage73",
                args.mode,
                "--child",
                temp,
            ]
            _, process = invoke(
                args.mode, Path(temp), command=command, telemetry=root / "status.json"
            )
            process["completed"] = True
    except (RuntimeError, OSError) as exc:
        process = dict(completed=False, error=str(exc))
    save(root / "resources.json", process)
    print(json.dumps(process, indent=2))


if __name__ == "__main__":
    main()
