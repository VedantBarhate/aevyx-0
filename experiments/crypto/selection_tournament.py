"""Two-round encrypted tournament with original score and identity propagation."""

import json
import sys
import tempfile
from pathlib import Path
from time import monotonic

from aevyx.crypto.openfhe_backend.context import context, decrypt, switching_setup
from experiments.crypto.openfhe_recovery import invoke, mark
from experiments.crypto.packed_dominance import remap

ROOT = Path("runs/stage_07_2/tournament")


def mux(cc, choice, left, right):
    return cc.EvalAdd(left, cc.EvalMult(choice, cc.EvalSub(right, left)))


def child(folder):
    report = dict(
        seconds={},
        levels={},
        slots=4,
        depth=17,
        scale_bits=33,
        security=["HEStd_128_classic", "STD128"],
    )

    def phase(name, call):
        mark(folder, name)
        start = monotonic()
        result = call()
        report["seconds"][name] = monotonic() - start
        return result

    try:
        fhe, cc = phase("context", lambda: context(4, 17, True, 33, 48, digits=5))
        report["ring"] = cc.GetRingDimension()
        if report["ring"] > 32768:
            raise RuntimeError(
                "Native secure ring exceeds the measured memory envelope"
            )
        keys = phase("ckks-keygen", cc.KeyGen)
        lwe_key, lwe = phase(
            "fhew-setup", lambda: switching_setup(fhe, cc, 4, False, False)
        )
        phase("switching-keys", lambda: cc.EvalSchemeSwitchingKeyGen(keys, lwe_key))
        phase("rotation-keys", lambda: cc.EvalRotateKeyGen(keys.secretKey, [1, 2]))
        p = (1 << 25) // (2 * lwe.GetBeta())
        phase("precompute", lambda: cc.EvalCompareSwitchPrecompute(p, 512))
        values = [5.0, -2.0, 5.00423639, 0.25]
        ct = phase(
            "encode",
            lambda: cc.Encrypt(keys.publicKey, cc.MakeCKKSPackedPlaintext(values)),
        )
        left = remap(cc, ct, [(0, 0, 1), (2, 1, 1)], 4)
        right = remap(cc, ct, [(1, 0, 1), (3, 1, 1)], 4)
        first = phase(
            "first-comparison", lambda: cc.EvalCompareSchemeSwitching(left, right, 4, 4)
        )
        scores = phase("first-score-mux", lambda: mux(cc, first, left, right))
        identities = cc.EvalAdd(first, cc.MakeCKKSPackedPlaintext([0, 2, 0, 0]))
        report["levels"].update(
            first_comparison=first.GetLevel(),
            scores=scores.GetLevel(),
            identities=identities.GetLevel(),
        )
        shifted_scores = cc.EvalRotate(scores, 1)
        second = phase(
            "final-comparison",
            lambda: cc.EvalCompareSchemeSwitching(scores, shifted_scores, 4, 4),
        )
        winner = phase(
            "final-identity-mux",
            lambda: mux(cc, second, identities, cc.EvalRotate(identities, 1)),
        )
        selected = phase(
            "final-score-mux", lambda: mux(cc, second, scores, shifted_scores)
        )
        report["levels"].update(
            final_comparison=second.GetLevel(),
            final_identity=winner.GetLevel(),
            final_score=selected.GetLevel(),
        )
        # Trusted diagnostics run after the complete encrypted result exists.
        decoded = phase(
            "trusted-identity-verification",
            lambda: decrypt(cc, keys.secretKey, winner, 1),
        )[0]
        report.update(
            decoded_identity=decoded,
            expected_identity=2,
            passed=abs(decoded - 2) <= 0.01,
        )
        observed = decrypt(cc, keys.secretKey, scores, 2)
        report["first_score_max_error"] = max(
            abs(x - y) for x, y in zip(observed, (values[0], values[2]))
        )
        report["first_indicator_max_error"] = max(
            abs(x) for x in decrypt(cc, keys.secretKey, first, 2)
        )
        report["final_score_error"] = abs(
            decrypt(cc, keys.secretKey, selected, 1)[0] - values[2]
        )
        report["final_indicator_error"] = abs(
            decrypt(cc, keys.secretKey, second, 1)[0] - 1
        )
    except (RuntimeError, ValueError, AttributeError, TypeError) as exc:
        report.update(passed=False, error=str(exc))
    (ROOT / "native.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        child(Path(sys.argv[2]))
        return
    try:
        with tempfile.TemporaryDirectory(prefix="aevyx-tournament-") as folder:
            command = [
                sys.executable,
                "-m",
                "experiments.crypto.selection_tournament",
                "--child",
                folder,
            ]
            _, result = invoke(
                "tournament",
                Path(folder),
                command=command,
                telemetry=ROOT / "status.json",
            )
        result["passed"] = json.loads((ROOT / "native.json").read_text())["passed"]
    except (RuntimeError, OSError) as exc:
        result = dict(passed=False, error=str(exc))
    (ROOT / "resources.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
