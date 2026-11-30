"""Verify and archive the local Stage 1 and Stage 2 research artifacts."""
from pathlib import Path
from shutil import copyfile

from aevyx.checkpoint import CHECKPOINTS, write_json
from aevyx.config import ROOT
from experiments.protocol import ORIGINAL_SHA, RUNS
from scripts.prepare_dataset import file_hash

DATA_HASHES = {
    "data/raw/aevyx_corpus_0.txt": "a0b0d70555e08df0477739e4e82b854e6d57bbb7caaa226e15a02a0d50f7aa45",
    "data/processed/train.txt": "365aa5962e8f31e9937569eea1aa2b285a41ac93af21e51f074bb74b908f1494",
    "data/processed/validation.txt": "afeb07d41e97c2874e663306c33ed4356d3f5aa337c239e19dca7503b336680d",
    "data/processed/test.txt": "b1fff8ead97b2df51c71d267243c5b116245b573ab880145f31567adf0fa69f3",
    "data/processed/tokenizer.json": "350706634668fd2b803c13e79055536b3f771ad34a6f1ec1134e5cc1883183a1",
    "data/processed/metadata.json": "d0ee6e458879bfb71f755213255d4be4d38161a5003f3b46be4072d4a42412ea",
}


def archive(source: Path, destination: Path, expected: str | None = None) -> str:
    """Copy a verified artifact once, checking any existing archive."""
    digest = file_hash(source)
    if expected is not None and digest != expected:
        raise ValueError(f"Unexpected hash for {source}: {digest}")
    if not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, destination)
    if file_hash(destination) != digest:
        raise ValueError(f"Archive at {destination} differs from {source}")
    return digest


def main() -> None:
    """Save Stage 3's preservation evidence before original characterization."""
    checks = {}
    for name, expected in DATA_HASHES.items():
        digest = file_hash(ROOT / name)
        if digest != expected:
            raise ValueError(f"Existing dataset file {name} disagrees with Stage 1")
        checks[name] = digest
    copies = [(CHECKPOINTS / name, CHECKPOINTS / "stage_02" / name, ORIGINAL_SHA)
              for name in ("aevyx0_best.pt", "aevyx0_last.pt")]
    copies.extend((ROOT / "runs" / "full" / name, ROOT / "runs" / "stage_02" / name, None)
                  for name in ("history.json", "test.json", "samples.json"))
    copies.append((ROOT / "configs/aevyx0.yaml", ROOT / "runs/stage_02/aevyx0.yaml", None))
    for source, destination, expected in copies:
        digest = archive(source, destination, expected)
        checks[source.relative_to(ROOT).as_posix()] = digest
        checks[destination.relative_to(ROOT).as_posix()] = digest
    write_json(RUNS / "preservation.json", {"sha256": checks})
    print("Verified and archived the original Stage 2 artifacts.")


if __name__ == "__main__":
    main()
