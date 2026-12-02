"""Read only known compact, public research evidence."""

import csv
import json

from aevyx.config import ROOT

TABLES = {
    "Language model": "model_evaluation.csv",
    "Numerical accuracy": "numerical_accuracy.csv",
    "Backend comparison": "backend_comparison.csv",
    "Performance and projections": "performance_history.csv",
    "Verification coverage": "verification_coverage.csv",
}
REPLAYS = {
    "Stage 6 — private CKKS generation": "docs/stage_06_report.md",
    "Stage 7.6 — private integrated prediction": "docs/final_integrated_inference.md",
    "Stage 8 — public-trivial autonomous generation": "docs/stage_08_report.md",
    "Stage 9 — encrypted HTTP": "docs/stage_09_loopback_evidence.json",
    "Stage 10 — evaluation": "results/stage_10/stage10_checks.json",
}


def table(name):
    with (ROOT / "results/stage_10" / TABLES[name]).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def replay(name):
    path = ROOT / REPLAYS[name]
    source = path.read_text(encoding="utf-8-sig")
    return json.loads(source) if path.suffix == ".json" else source
