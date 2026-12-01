"""Screen the 432-bit Stage 5 profile on native Stage 4 primitives."""

import json
from pathlib import Path

from experiments.crypto.compare_profiles import Laboratory
from experiments.crypto.model_fixtures import fixtures
from experiments.crypto.stage5 import profiles, save
from training.metrics import peak_memory_bytes


def main() -> None:
    """Record native arithmetic, depth, residual and model projection probes."""
    config = profiles()["extended_precision"]
    lab = Laboratory(config, dict(seed=42, repetitions=1, warmup=0))
    cases, _, provenance = fixtures([16], 42)
    save(
        "profiles/extended_precision",
        dict(
            profile=config.__dict__,
            keys=lab.keys,
            arithmetic=lab.arithmetic(8),
            polynomial=lab.polynomial(),
            depth=lab.depth(),
            model=lab.model_cases(
                [case for case in cases if case["fixture"] == "validation"]
            ),
            provenance=provenance,
            peak_bytes=peak_memory_bytes(),
        ),
    )
    p = Path("runs/stage_05/profiles/extended_precision.json")
    data = json.loads(p.read_text(encoding="utf-8"))
    print("Extended profile native depth:", len(data["depth"]["square"]) - 2)


if __name__ == "__main__":
    main()
