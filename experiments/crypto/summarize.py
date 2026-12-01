"""Summarize measured profiles and rank Stage 5 starting points."""
import json

from aevyx.crypto.config import load_profiles
from experiments.crypto.compare_profiles import RUN, save


def read(section: str, profile: str) -> dict:
    """Read the full-profile artifact for one experiment."""
    return json.loads((RUN / section / f"{profile}.json").read_text(encoding="utf-8"))


def summarize() -> dict:
    """Evaluate measured depth, fixture accuracy and resource limits."""
    outcome = {}
    for name, config in load_profiles().items():
        try:
            keys = read("keys", name)
            cases = read("model_fixtures", name)
            chains = read("depth", name)["chains"]
            benchmarks = read("benchmarks", name)
            polynomial = read("polynomial", name)
            isolation = read("isolation", name)
        except FileNotFoundError as exc:
            outcome[name] = {"status": "incomplete", "reason": str(exc)}
            continue
        protocol = cases["protocol"]

        def meets(error):
            return (error["nonfinite"] == 0 and error["mean"] <= protocol["mean_error_target"]
                    and error["max"] <= protocol["max_error_target"])

        def passed(row):
            return row["status"] == "ok" and meets(row["errors"])

        actual = [r for r in cases["operations"] if r["fixture"] == "validation"]
        stress = [r for r in cases["operations"] if r["fixture"] == "synthetic_stress"]
        short_names = ("residual", "dot_then_multiply", "projection_then_polynomial",
                       "polynomial_then_projection")
        short = {k: all("errors" in r and meets(r["errors"]) for r in chains[k][1:]) for k in short_names}
        def depth(mode, *, threshold=False):
            steps = chains[mode][1:]
            return next((i for i, r in enumerate(steps) if "errors" not in r or
                         (threshold and not meets(r["errors"]))), len(steps))

        operation_rows = (cases["operations"] + benchmarks["operations"] + polynomial["operations"])
        output = dict(
            status="measured", key_bytes=keys["public_bytes"],
            peak_bytes=benchmarks["peak_bytes"], slots=config.degree//2,
            isolated_model_pass=sum(passed(r) for r in actual), isolated_model_count=len(actual),
            stress_pass=sum(passed(r) for r in stress), stress_count=len(stress),
            model_max_error=max((r["errors"]["max"] for r in actual if r["status"] == "ok"), default=None),
            stress_max_error=max((r["errors"]["max"] for r in stress if r["status"] == "ok"), default=None),
            all_operation_max_error=max((r["errors"]["max"] for r in operation_rows
                                         if r["status"] == "ok" and "max" in r["errors"]), default=None),
            failed_benchmark_operation_count=sum(r["status"] != "ok" for r in benchmarks["operations"]),
            short_chain_targets=short, isolated_process_ok=(
                not isolation["has_secret_key"] and meets(isolation["errors"])),
            native_depth={mode: depth(mode) for mode in ("square", "plain", "alternating")},
            target_depth={mode: depth(mode, threshold=True) for mode in ("square", "plain", "alternating")},
            failed_chains={name: next(r["error"] for r in rows if "error" in r)
                           for name, rows in chains.items() if any("error" in r for r in rows)},
        )
        outcome[name] = output
    candidates = {name: row for name, row in outcome.items()
                  if row["status"] == "measured" and row["isolated_process_ok"]
                  and row["isolated_model_pass"] == row["isolated_model_count"]
                  and all(row["short_chain_targets"].values())}
    # Eight levels is a theoretical starting budget after folding/fusion. Prioritize
    # achieving it within the numerical targets, then measured primitive precision.
    preferred = min(candidates, key=lambda name: (
        min(candidates[name]["target_depth"].values()) < 8,
        candidates[name]["model_max_error"],
        -min(candidates[name]["target_depth"].values()),
    ), default=None)
    return dict(profiles=outcome, preferred_profile=preferred,
                preferred_layout="row" if preferred else None, theoretical_target_levels=8,
                full_graph_validated=False)


def main() -> None:
    """Save and show the measured Stage 4 comparison."""
    result = summarize()
    save("final_comparison/results.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
