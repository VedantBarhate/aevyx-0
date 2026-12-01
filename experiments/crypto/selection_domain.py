"""Check large-modulus support without building additional bootstrapping keys."""

import json
import sys
import tempfile
from time import monotonic
from pathlib import Path

from aevyx.crypto.openfhe_backend.context import context, decrypt, switching_setup
from experiments.crypto.openfhe_recovery import invoke, mark


def main():
    results = []
    for log_q, scale in ((25, 512), (26, 1024), (29, 1024), (30, 1024)):
        row = dict(
            log_q=log_q,
            scale=scale,
            ckks_security="HEStd_128_classic",
            lwe_security="STD128",
        )
        try:
            fhe, cc = context(2, 12, True, 32, 48)
            key, lwe = switching_setup(fhe, cc, 2, False, False, log_q=log_q)
            p = (1 << log_q) // (2 * lwe.GetBeta())
            row.update(
                accepted_setup=True,
                lwe_dimension=lwe.Getn(),
                ring=cc.GetRingDimension(),
                lwe_base_modulus=lwe.Getq(),
                nominal_plaintext_modulus=p,
                nominal_half_range=p / (2 * scale),
                nominal_step=1 / scale,
            )
            del key, lwe, cc
        except (RuntimeError, ValueError) as exc:
            row.update(accepted_setup=False, error=str(exc))
        results.append(row)
    path = Path("runs/stage_07_2/comparison_domain/setup.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


def evaluate_native(folder):
    output = Path("runs/stage_07_2/comparison_domain/native.json")
    result = dict(
        security=["HEStd_128_classic", "STD128"], log_q=26, scale=1024, batches=[]
    )
    try:
        mark(folder, "larger-modulus-context")
        fhe, cc = context(4, 12, True, 32, 48)
        keys = cc.KeyGen()
        sk, lwe = switching_setup(fhe, cc, 4, False, False, log_q=26)
        p = (1 << 26) // (2 * lwe.GetBeta())
        result.update(
            ring=cc.GetRingDimension(), lwe_dimension=lwe.Getn(), plaintext_modulus=p
        )
        mark(folder, "larger-modulus-switching-keygen")
        cc.EvalSchemeSwitchingKeyGen(keys, sk)
        cc.EvalCompareSwitchPrecompute(p, 1024)
        for i, values in enumerate(
            (
                [-0.001, 0.001, -0.00423639, 0.00423639],
                [-78.459647, 78.459647, -0.0001, 0.0001],
            )
        ):
            mark(folder, f"larger-modulus-compare-{i}")
            now = monotonic()
            left = cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext(values))
            right = cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext([0.0] * 4))
            ct = cc.EvalCompareSchemeSwitching(left, right, 4, 4)
            actual = decrypt(cc, keys.secretKey, ct, 4)
            result["batches"].append(
                dict(
                    differences=values,
                    decoded=actual,
                    correct=[(v > 0.5) == (d < 0) for v, d in zip(actual, values)],
                    seconds=monotonic() - now,
                    level=ct.GetLevel(),
                )
            )
            output.write_text(
                json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
            )
        result["completed"] = True
    except (RuntimeError, AttributeError, ValueError, TypeError) as exc:
        result.update(completed=False, error=str(exc))
    output.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def supervised_native():
    root = Path("runs/stage_07_2/comparison_domain")
    root.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="aevyx-domain-") as path:
            cmd = [
                sys.executable,
                "-m",
                "experiments.crypto.selection_domain",
                "--child",
                path,
            ]
            _, report = invoke(
                "larger-modulus",
                Path(path),
                command=cmd,
                telemetry=root / "status.json",
            )
        report["completed"] = json.loads((root / "native.json").read_text())[
            "completed"
        ]
    except (RuntimeError, OSError) as exc:
        report = dict(completed=False, error=str(exc))
    (root / "resources.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["--native"]:
        supervised_native()
    elif len(sys.argv) == 3 and sys.argv[1] == "--child":
        evaluate_native(Path(sys.argv[2]))
    else:
        main()
