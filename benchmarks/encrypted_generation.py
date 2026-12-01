"""Summarize measured sequential requests and same-input thread comparisons."""

import json
from collections import defaultdict
from statistics import mean, median

from experiments.crypto.stage6 import RUN, save


def summarize(rows):
    """Return performance, agreement and wire counts for completed or partial cases."""
    steps = [step for row in rows for step in row["steps"]]
    warm = sum(row["warm_seconds"] for row in rows)
    visible = sum(row["visible"] for row in rows)
    tokens = sum(row["tokens"] for row in rows)
    sessions = {}
    for row in rows:
        previous = sessions.get(row["session"])
        if previous is None or row["total_wire_bytes"] > previous["total_wire_bytes"]:
            sessions[row["session"]] = row
    setup = sum(row["setup_seconds"] for row in sessions.values())

    def average(key):
        return mean(x[key] for x in steps) if steps else None

    diagnostics = [x["verification"] for x in steps if x["verification"]]
    operation = defaultdict(float)
    for step in steps:
        for node in step["trace"]:
            operation[node["operation"]] += node["seconds"]
    return dict(
        sequences=len(rows),
        completed=sum(row["complete"] for row in rows),
        interrupted=sum(not row["complete"] for row in rows),
        attempted=sum(row["attempts"] for row in rows),
        failed=sum(row["failures"] for row in rows),
        steps=len(steps),
        mean_context=average("context"),
        mean_prediction_seconds=average("seconds"),
        median_prediction_seconds=median(x["seconds"] for x in steps)
        if steps
        else None,
        min_prediction_seconds=min((x["seconds"] for x in steps), default=None),
        max_prediction_seconds=max((x["seconds"] for x in steps), default=None),
        mean_first_character_seconds=mean(
            x["first_character_seconds"]
            for x in rows
            if x["first_character_seconds"] is not None
        )
        if any(x["first_character_seconds"] is not None for x in rows)
        else None,
        warm_seconds=warm,
        setup_seconds=setup,
        visible=visible,
        tokens=tokens,
        warm_chars_per_minute=60 * visible / warm if warm else None,
        warm_tokens_per_minute=60 * tokens / warm if warm else None,
        cold_chars_per_minute=60 * visible / (warm + setup) if warm + setup else None,
        input_bytes=sum(x["input_bytes"] for x in steps),
        output_bytes=sum(x["output_bytes"] for x in steps),
        public_bytes=sum(x["setup"]["public_bytes"] for x in sessions.values()),
        total_wire_bytes=sum(x["total_wire_bytes"] for x in sessions.values()),
        setup_metadata_bytes=sum(
            x["setup"]["sent_bytes"]
            + x["setup"]["received_bytes"]
            - x["setup"]["public_bytes"]
            for x in sessions.values()
        ),
        request_framing_bytes=sum(
            x["ipc"]["sent_bytes"] - x["input_bytes"] for x in steps if "ipc" in x
        ),
        response_framing_bytes=sum(
            x["ipc"]["received_bytes"]
            - x["ipc"]["diagnostics_bytes"]
            - x["output_bytes"]
            for x in steps
            if "ipc" in x
        ),
        response_diagnostics_bytes=sum(
            x["ipc"]["diagnostics_bytes"] for x in steps if "ipc" in x
        ),
        local_agreement=mean(x["agree"] for x in diagnostics) if diagnostics else None,
        exact=sum(bool(x["trajectory"] and x["trajectory"]["exact"]) for x in rows),
        mae=mean(x["errors"]["mean"] for x in diagnostics) if diagnostics else None,
        max_error=max((x["errors"]["max"] for x in diagnostics), default=None),
        minimum_margin=min((x["margin"] for x in diagnostics), default=None),
        logit_range=[
            min(x["logits_min"] for x in steps),
            max(x["logits_max"] for x in steps),
        ]
        if steps
        else None,
        nonfinite=sum(x["errors"]["nonfinite"] for x in diagnostics),
        peak={
            k: max((x["peak"].get(k, 0) for x in rows), default=0)
            for k in ("client", "worker", "combined")
        },
        worker_cpu_seconds=sum(
            (x.get("ipc", {}).get("worker_cpu_seconds") or 0) for x in steps
        ),
        evaluator_wall_seconds=sum(x["evaluator_seconds"] for x in steps),
        operations_seconds=dict(sorted(operation.items(), key=lambda key: -key[1])),
        sessions=[
            dict(
                session=x["session"],
                worker=x["worker_pid"],
                closed=x["session_closed"],
                exit_code=x.get("worker_exit_code"),
                setup=x["setup_seconds"],
                initializations=x["initializations"],
                public_transmissions=x["public_transmissions"],
            )
            for x in sessions.values()
        ],
    )


def load(folder):
    """Read completed public records in stable order."""
    return [
        json.loads(x.read_text(encoding="utf-8"))
        for x in sorted((RUN / folder).glob("*.json"))
    ]


def main():
    """Publish the report inputs without performing another encrypted run."""
    baseline, extended = load("generation"), load("extended")
    primary = baseline + extended
    result = dict(
        baseline=summarize(baseline),
        smoke=summarize(load("smoke")),
        extended=summarize(extended),
        primary=summarize(primary),
        threads={str(n): summarize(load(f"threads/{n}")) for n in (1, 2, 4)},
    )
    save("benchmarks/comparison", result)
    save(
        "equivalence/encrypted",
        {
            row["id"]: dict(
                trajectory=row["trajectory"],
                local=[step["verification"] for step in row["steps"]],
            )
            for row in primary
        },
    )
    save(
        "divergence/cases",
        {
            row["id"]: row["trajectory"]
            for row in primary
            if row["trajectory"] and not row["trajectory"]["exact"]
        },
    )
    save(
        "eos/cases",
        {
            row["id"]: dict(tokens=row["generated"], trajectory=row["trajectory"])
            for row in primary
            if row["stop_reason"] == "eos"
        },
    )
    save("sessions/primary", {"sessions": result["primary"]["sessions"]})
    save(
        "profiling/native_operations",
        {"baseline_seconds": result["baseline"]["operations_seconds"]},
    )
    thread_runs = {n: row for n, row in result["threads"].items() if row["steps"]}
    if len(thread_runs) == 3:
        best = min(thread_runs, key=lambda n: thread_runs[n]["mean_prediction_seconds"])
        save(
            "final_comparison/configuration",
            dict(
                selected_profile="extended_precision",
                selected_threads=2,
                fastest_short_context_threads=int(best),
                selected_graph="Stage 5 periodic row carriers",
                thread_study_contexts=[1, 2, 3],
            ),
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
