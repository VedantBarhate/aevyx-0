"""Packed encrypted pairwise dominance feasibility experiment."""

import argparse
import json
import sys
import tempfile
from itertools import combinations
from pathlib import Path
from time import monotonic

from aevyx.crypto.openfhe_backend.context import context, decrypt, switching_setup
from experiments.crypto.openfhe_recovery import invoke, mark

ROOT = Path("runs/stage_07_2")
SLOTS = 8


def schedule(count):
    """Give each candidate one oriented factor per opponent."""
    ids = (*range(30), 31) if count == 31 else tuple(range(count))
    pairs = list(combinations(ids, 2))
    indexes = {pair: index for index, pair in enumerate(pairs)}
    opponents = [[j for j in ids if j != i] for i in ids]
    factors = [
        [(indexes[tuple(sorted((i, j)))], i < j) for i, j in zip(ids, column)]
        for column in zip(*opponents)
    ]
    return pairs, factors


def rotation_steps(pairs, factors, slots=SLOTS):
    """Derive the union of rotations used by packing and reconstruction."""
    shifts = {
        (src - (index % slots)) % slots
        for index, pair in enumerate(pairs)
        for src in pair
    }
    shifts.update(
        (index % slots - dest) % slots
        for column in factors
        for dest, (index, _) in enumerate(column)
    )
    return sorted(shifts - {0})


def remap(cc, ct, entries, slots=SLOTS):
    """Apply sparse public slot permutations and signed coefficients."""
    diagonals = {}
    for source, dest, coefficient in entries:
        shift = (source - dest) % slots
        mask = diagonals.setdefault(shift, [0.0] * slots)
        mask[dest] += coefficient
    terms = []
    for shift, mask in diagonals.items():
        selected = cc.EvalRotate(ct, shift) if shift else ct
        terms.append(cc.EvalMult(selected, cc.MakeCKKSPackedPlaintext(mask)))
    total = terms[0]
    for term in terms[1:]:
        total = cc.EvalAdd(total, term)
    return total


def product(cc, factors):
    while len(factors) > 1:
        factors = [cc.EvalMult(a, b) for a, b in zip(factors[::2], factors[1::2])] + (
            factors[-1:] if len(factors) % 2 else []
        )
    return factors[0]


def native(folder, count, *, lean=False, rank=False):
    """Encrypt one input, evaluate the complete small circuit, decrypt final outputs."""
    slots, depth, scale_bits = (count, 17, 33) if lean else (8, 19, 34)
    report = {
        "candidates": count,
        "slots": slots,
        "depth": depth,
        "scale_bits": scale_bits,
        "first_modulus_bits": 48,
        "hybrid_digits": 5,
        "security": ["HEStd_128_classic", "STD128"],
        "seconds": {},
    }

    def phase(name, call):
        mark(folder, name)
        now = monotonic()
        result = call()
        report["seconds"][name] = monotonic() - now
        return result

    pairs, factors = schedule(count)
    try:
        fhe, cc = phase(
            "context", lambda: context(slots, depth, True, scale_bits, 48, digits=5)
        )
        report["ring"] = cc.GetRingDimension()
        if report["ring"] > 32768:
            raise RuntimeError(
                "Native secure ring exceeds the measured memory envelope"
            )
        keys = phase("ckks-keygen", cc.KeyGen)
        lwe_key, lwe = phase(
            "fhew-setup", lambda: switching_setup(fhe, cc, slots, False, False)
        )
        phase("switching-keygen", lambda: cc.EvalSchemeSwitchingKeyGen(keys, lwe_key))
        phase(
            "packing-keys",
            lambda: cc.EvalRotateKeyGen(
                keys.secretKey, rotation_steps(pairs, factors, slots)
            ),
        )
        report["rotation_steps"] = rotation_steps(pairs, factors, slots)
        modulus = (1 << 25) // (2 * lwe.GetBeta())
        report.update(
            plaintext_modulus=modulus, lwe_dimension=lwe.Getn(), comparison_scale=512
        )
        cc.EvalCompareSwitchPrecompute(modulus, 512)
        logits = [-2.0, 5.0, 5.0, 0.25, -5.0, 1.5, -1.5, 3.0][:count]
        expected = 1
        ct = cc.Encrypt(
            keys.publicKey, cc.MakeCKKSPackedPlaintext(logits + [0.0] * (slots - count))
        )
        # Only encrypted data and public wiring enter the comparison and reduction.
        bits = []
        for index in range(0, len(pairs), slots):
            batch = pairs[index : index + slots]
            left, right = phase(
                f"pack-{index // slots}",
                lambda: (
                    remap(
                        cc,
                        ct,
                        [(i, lane, 1.0) for lane, (i, _) in enumerate(batch)],
                        slots,
                    ),
                    remap(
                        cc,
                        ct,
                        [(j, lane, 1.0) for lane, (_, j) in enumerate(batch)],
                        slots,
                    ),
                ),
            )
            report["packed_level"] = left.GetLevel()
            bits.append(
                phase(
                    f"compare-{index // slots}",
                    lambda: cc.EvalCompareSchemeSwitching(left, right, slots, slots),
                )
            )
        report["compare_level"] = bits[0].GetLevel()

        def assemble():
            values = []
            for column in factors:
                packed = []
                for batch_id, comparison in enumerate(bits):
                    entries = [
                        (index % slots, dest, -1.0 if invert else 1.0)
                        for dest, (index, invert) in enumerate(column)
                        if index // slots == batch_id
                    ]
                    if entries:
                        packed.append(remap(cc, comparison, entries, slots))
                total = packed[0]
                for term in packed[1:]:
                    total = cc.EvalAdd(total, term)
                complements = [float(invert) for _, invert in column] + [0.0] * (
                    slots - count
                )
                values.append(
                    cc.EvalAdd(total, cc.MakeCKKSPackedPlaintext(complements))
                )
            return values

        favorable = phase("reconstruct", assemble)
        bits.clear()
        report["factor_level"] = favorable[0].GetLevel()
        raw = phase("balanced-product", lambda: product(cc, favorable))
        report["raw_level"] = raw.GetLevel()
        outputs = {"raw": raw}

        def sharpen():
            sq = cc.EvalMult(raw, raw)
            mult = cc.EvalAdd(cc.EvalNegate(cc.EvalAdd(raw, raw)), 3.0)
            return cc.EvalMult(sq, mult)

        try:
            outputs["corrected"] = phase("cubic", sharpen)
            report["corrected_level"] = outputs["corrected"].GetLevel()
        except RuntimeError as exc:
            report["corrected"] = {"error": str(exc)}
        if rank or count == 8:

            def rank_threshold():
                total = favorable[0]
                for factor in favorable[1:]:
                    total = cc.EvalAdd(total, factor)
                cutoff = cc.EvalAdd(cc.EvalSub(total, total), count - 1.5)
                report["rank_input_level"] = total.GetLevel()
                return cc.EvalCompareSchemeSwitching(cutoff, total, slots, slots)

            try:
                outputs["rank_threshold"] = phase("rank-threshold", rank_threshold)
                report["rank_output_level"] = outputs["rank_threshold"].GetLevel()
            except RuntimeError as exc:
                report["rank_threshold"] = {"error": str(exc)}
        # Independent final verification for the raw and corrected circuits.
        for name, output in outputs.items():
            try:
                decoded = phase(
                    "verify-" + name, lambda: decrypt(cc, keys.secretKey, output, count)
                )
                error = max(abs(x - int(i == expected)) for i, x in enumerate(decoded))
                report[name] = dict(
                    indicator=decoded,
                    winner=max(range(count), key=decoded.__getitem__),
                    max_error=error,
                    sum_error=abs(sum(decoded) - 1),
                    ciphertext_bytes=len(fhe.Serialize(output, fhe.BINARY)),
                    noise_scale_degree=output.GetNoiseScaleDeg(),
                )
            except RuntimeError as exc:
                report[name] = {"error": str(exc)}
        report["input_ciphertext_bytes"] = len(fhe.Serialize(ct, fhe.BINARY))
        report["expected"] = expected
        report["passed"] = any(
            r.get("winner") == expected
            and r["max_error"] <= 0.01
            and r["sum_error"] <= 0.01
            for name, r in report.items()
            if name in {"raw", "corrected", "rank_threshold"}
        )
    except (RuntimeError, ValueError, AttributeError, TypeError) as exc:
        report.update(passed=False, error=str(exc))
    target = (
        ROOT
        / "pairwise_dominance"
        / (f"{count}" + ("-lean" if lean else "") + ("-rank" if rank else "") + ".json")
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("count", type=int, choices=(4, 8))
    parser.add_argument("--child", type=Path)
    parser.add_argument("--lean", action="store_true")
    parser.add_argument("--rank", action="store_true")
    args = parser.parse_args()
    label = (
        f"{args.count}"
        + ("-lean" if args.lean else "")
        + ("-rank" if args.rank else "")
    )
    if args.child:
        native(args.child, args.count, lean=args.lean, rank=args.rank)
        return
    target = ROOT / "pairwise_dominance"
    target.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="aevyx-dominance-") as tmp:
            _, report = invoke(
                "dominance",
                Path(tmp),
                telemetry=target / f"{label}-status.json",
                command=[
                    sys.executable,
                    "-m",
                    "experiments.crypto.packed_dominance",
                    str(args.count),
                    "--child",
                    tmp,
                    *(["--lean"] if args.lean else []),
                    *(["--rank"] if args.rank else []),
                ],
            )
        report["passed"] = json.loads((target / f"{label}.json").read_text())["passed"]
    except (RuntimeError, OSError) as exc:
        report = dict(passed=False, error=str(exc))
    (target / f"{label}-resources.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
