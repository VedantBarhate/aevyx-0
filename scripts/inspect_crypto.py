"""Read measured Stage 4 profile results without loading keys or TenSEAL."""
import json

from experiments.crypto.compare_profiles import RUN
from aevyx.crypto.config import load_profiles


def main() -> None:
    """Print measured sizes, depth, and errors when artifacts are available."""
    for name in load_profiles():
        keys = RUN / f"keys/{name}.json"
        if not keys.exists():
            print(f"{name}: no measured results")
            continue
        data = json.loads(keys.read_text())
        depth_file = RUN / f"depth/{name}.json"
        if not depth_file.exists():
            print(f"{name}: {data['public_bytes']:,} public bytes, depth pending")
            continue
        depth = json.loads(depth_file.read_text())["chains"]
        print(f"{name}: {data['public_bytes']:,} public bytes, "
              f"{len([row for row in depth['square'] if 'errors' in row])} successful squarings")


if __name__ == "__main__":
    main()
