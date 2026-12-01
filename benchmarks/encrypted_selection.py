"""Summarize measured OpenFHE results and resource stops by experiment."""

import json
from pathlib import Path


def main():
    root = Path("runs/stage_07")
    for folder in ("native", "resources"):
        for path in sorted((root / folder).glob("*.json")):
            row = json.loads(path.read_text(encoding="utf-8"))
            peak = row.get("peak_bytes", row.get("peak_rss_kib", 0) * 1024)
            passed = row.get("passed", row.get("exit_code") == 0)
            reason = row.get("stop_reason") or row.get("error") or ""
            print(
                f"{path.stem}: {'pass' if passed else 'incomplete'}, "
                f"{row['wall_seconds']:.2f} s, {peak / 1024**3:.3f} GiB {reason}"
            )


if __name__ == "__main__":
    main()
