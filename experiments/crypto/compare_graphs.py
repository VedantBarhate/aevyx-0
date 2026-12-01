"""Summarize actual inference attempts, accuracy and benchmark stages."""

import json
from collections import defaultdict

import numpy as np

from experiments.crypto.stage5 import RUN, save


def stats(values: list[float]) -> dict:
    """Summarize timings in seconds, with tail percentiles for larger samples."""
    array = np.asarray(values)
    return dict(
        count=len(array),
        mean=float(array.mean()),
        median=float(np.median(array)),
        min=float(array.min()),
        max=float(array.max()),
        std=float(array.std()),
        p95=float(np.percentile(array, 95)) if len(array) >= 20 else None,
    )


def group(rows: list[dict]) -> dict:
    """Count failures and aggregate only successfully decrypted logits."""
    results = [row for item in rows for row in item.get("predictions", [])]
    failures = sum(item["status"] != "ok" for item in rows)
    agreements = sum(x["agree"] for x in results)
    attempted = len(results) + failures
    categories = defaultdict(int)
    for result in results:
        if result["agree"]:
            key = (
                "agreement_with_sufficient_margin"
                if result["sufficient_margin"]
                else "agreement_without_margin_bound"
            )
        else:
            key = (
                "near_tie_disagreement"
                if result["margin"] < 0.01
                else "other_disagreement"
            )
        categories[key] += 1
    return dict(
        fixtures=len(rows),
        attempted=attempted,
        succeeded=len(results),
        failed=failures,
        greedy_agreement=agreements / len(results) if results else None,
        end_to_end=agreements / attempted if attempted else None,
        mean_error=float(np.mean([x["errors"]["mean"] for x in results]))
        if results
        else None,
        max_error=max((x["errors"]["max"] for x in results), default=None),
        rmse=float(np.sqrt(np.mean([x["errors"]["rmse"] ** 2 for x in results])))
        if results
        else None,
        nonfinite=sum(x["errors"]["nonfinite"] for x in results),
        margin_categories=dict(categories),
        min_margin=min((x["margin"] for x in results), default=None),
        repeats=[
            dict(
                fixture_id=item["fixture"]["id"],
                max_errors=[x["errors"]["max"] for x in item["predictions"]],
            )
            for item in rows
            if len(item.get("predictions", [])) > 1
        ],
    )


def main() -> None:
    """Write a comparison of measured profiles and standalone warm timing."""
    root = RUN / "affine_carrier"
    profile_rows = {}
    for name, mode in (("higher_precision", "smoke"), ("extended_precision", "full")):
        rows = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((root / mode / name).glob("*.json"))
        ]
        if not rows:
            continue
        profile_rows[name] = dict(
            overall=group(rows),
            groups={
                kind: group([r for r in rows if r["fixture"]["group"] == kind])
                for kind in ("natural", "low_margin")
            },
            failures=[
                dict(fixture=r["fixture"]["id"], error=r["error"])
                for r in rows
                if r["status"] != "ok"
            ],
            peak_bytes=max(r["peak_bytes"] or 0 for r in rows),
            public_bytes=rows[0]["public_bytes"],
            setup_seconds=rows[0]["setup_seconds"],
        )
    benchmarks = {}
    persistent = RUN / "persistent.json"
    if persistent.exists():
        data = json.loads(persistent.read_text(encoding="utf-8"))
        for context in sorted({row["context"] for row in data["rows"]}):
            rows = [row for row in data["rows"] if row["context"] == context]
            benchmarks[str(context)] = {
                key: stats([row[key] for row in rows])
                for key in (
                    "evaluator_seconds",
                    "total_seconds",
                    "encrypt_seconds",
                    "decrypt_seconds",
                    "embedding_seconds",
                    "tokenization_seconds",
                    "plaintext_seconds",
                    "torch_plaintext_seconds",
                )
            }
            benchmarks[str(context)].update(
                native_operation_seconds=stats(
                    [sum(op["seconds"] for op in row["trace"]) for row in rows]
                ),
                input_bytes=[r["input_bytes"] for r in rows],
                output_bytes=[r["output_bytes"] for r in rows],
            )
    report = dict(profiles=profile_rows, benchmarks=benchmarks)
    save("comparison", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
