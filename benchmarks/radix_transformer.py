"""Count the full radix schedule and project it from native component times."""

import json

from experiments.crypto.integer_width_analysis import save
from experiments.crypto.stage75 import ROOT


def counts(length):
    return {
        "affine_lanes": 72 + 16 * length,
        "affine_scalar_multiplies": 640 + 128 * length,
        "score_scalar_multiplies": length,
        "encrypted_multiplies": 16 * length,
        "squares": 16,
        "roundings": 96 + 18 * length,
        "adds_including_bias": 664 + 143 * length,
        "tournament_matches": 30,
    }


def read_measurement(name):
    path = ROOT / (name + "_results.json")
    if path.exists():
        report = json.loads(path.read_text())
        if report.get("exact"):
            return report
    return {}


def main():
    probe = read_measurement("probe")
    affine = read_measurement("public_affine")
    attention = read_measurement("dot_only") or probe
    micro = read_measurement("arithmetic_4") or probe
    query_seconds = affine.get("evaluation_seconds") or probe.get("query_seconds")
    result = {}
    for length in (1, 2, 4, 8, 12, 16):
        row = counts(length)
        if query_seconds is not None and "dot_seconds" in attention:
            # Dot includes eight private multiplies, accumulation and Q16 rounding.
            # Weighted probe includes one scalar score normalization, private multiplication
            # and two rescalings. Extra weighted lanes use the measured single-product rate.
            timings = micro.get("arithmetic_seconds", {})
            private_product = timings.get("multiply", attention["dot_seconds"] / 8)
            square = timings.get("square", private_product)
            rounding = (
                micro["rounding_seconds"] / micro["rounding_cases"] if micro else 0
            )
            row["projection_source"] = {
                "query": "public_affine" if affine else "probe",
                "attention": attention.get("input_origin", "probe"),
                "micro": "four-thread timings" if micro else "dot-equivalent products",
            }
            # Query equivalents include eight extra rounding operations for the down
            # projection. The weighted probe rounds one contribution per context row.
            remaining_roundings = 16 - length
            number_of_query_equivalents = row["affine_scalar_multiplies"] / 64
            row["projected_forward_seconds"] = (
                number_of_query_equivalents * query_seconds
                + length * attention["dot_seconds"]
                + length * attention["weighted_seconds"]
                + 7 * length * private_product
                + (8 * (length - 1) + 32) * timings.get("add", 0)
                + 16 * square
                + remaining_roundings * rounding
            )
        result[length] = row
    save(ROOT / "workload.json", result)


if __name__ == "__main__":
    main()
