"""Clean the raw corpus, stratify sentence splits and record provenance."""

import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

from aevyx.config import ROOT, SPLITS, load_config
from aevyx.tokenizer import CharacterTokenizer
from scripts.generate_corpus import RAW_PATH, candidate_labels, write_sentences

PROCESSED = ROOT / "data" / "processed"


def file_hash(path: Path) -> str:
    """Return the SHA-256 checksum of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sentence_stats(sentences: list[str], labels: dict[str, tuple[str, str]]) -> dict[str, Any]:
    """Summarize sentence lengths, categories, templates and character usage."""
    counts = Counter("".join(sentences))
    lengths = [len(sentence) for sentence in sentences]
    return {
        "sentences": len(sentences),
        "characters": sum(counts.values()),
        "character_frequency": dict(counts),
        "vocabulary_usage": sorted(counts),
        "sentence_length": {"min": min(lengths), "max": max(lengths), "mean": mean(lengths)},
        "duplicates": len(sentences) - len(set(sentences)),
        "categories": dict(Counter(labels[sentence][0] for sentence in sentences)),
        "templates": dict(Counter(labels[sentence][1] for sentence in sentences)),
    }


def split_sentences(sentences: list[str], ratios: dict[str, float], seed: int,
                    labels: dict[str, tuple[str, str]]) -> dict[str, list[str]]:
    """Distribute category groups proportionally while meeting exact global quotas."""
    rng = random.Random(seed)
    quotas = {name: math.floor(len(sentences) * ratios[name]) for name in SPLITS}
    remainder_order = sorted(SPLITS, key=lambda name: -(len(sentences) * ratios[name] - quotas[name]))
    for name in remainder_order[:len(sentences) - sum(quotas.values())]:
        quotas[name] += 1

    groups: dict[str, list[str]] = defaultdict(list)
    for sentence in sorted(sentences):
        groups[labels[sentence][0]].append(sentence)
    splits: dict[str, list[str]] = {name: [] for name in SPLITS}
    for category in sorted(groups):
        group = groups[category]
        rng.shuffle(group)
        assigned = dict.fromkeys(SPLITS, 0)
        for sentence in group:
            name = max(
                (split for split in SPLITS if len(splits[split]) < quotas[split]),
                key=lambda split: len(group) * ratios[split] - assigned[split],
            )
            splits[name].append(sentence)
            assigned[name] += 1
    for split in splits.values():
        rng.shuffle(split)
    return splits


def prepare_dataset(raw_path: Path, output_dir: Path, config: dict[str, Any]) -> dict[str, Any]:
    """Normalize and deduplicate the corpus, then write reproducible split artifacts."""
    tokenizer = CharacterTokenizer()
    sentences = {}
    duplicates = blank_lines = 0
    with raw_path.open(encoding="utf-8") as raw:
        for line_number, line in enumerate(raw, 1):
            sentence = tokenizer.normalize(line)
            if not sentence:
                blank_lines += 1
                continue
            try:
                tokenizer.encode(sentence)
            except ValueError as exc:
                raise ValueError(f"{raw_path}, line {line_number}: {exc}") from exc
            if sentence in sentences:
                duplicates += 1
            sentences[sentence] = None
    expected = config["corpus"]["target_size"]
    if len(sentences) != expected:
        raise ValueError(f"Expected {expected} unique cleaned sentences, got {len(sentences)}")

    candidates = candidate_labels()
    labels = {sentence: candidates.get(sentence, ("uncategorized", "uncategorized"))
              for sentence in sentences}
    ratios = config["dataset"]["splits"]
    seed = config["reproducibility"]["seed"]
    splits = split_sentences(list(sentences), ratios, seed, labels)
    if any(not split for split in splits.values()):
        raise ValueError("Each split needs at least one sentence; increase corpus size or adjust ratios")

    hashes = {"raw": file_hash(raw_path)}
    for name, split in splits.items():
        path = output_dir / f"{name}.txt"
        write_sentences(path, split)
        hashes[name] = file_hash(path)
    tokenizer_path = output_dir / "tokenizer.json"
    tokenizer.save(tokenizer_path)
    hashes["tokenizer"] = file_hash(tokenizer_path)

    metadata = {
        "corpus": {"name": config["corpus"]["name"], "version": config["corpus"]["version"]},
        "seed": seed,
        "split_ratios": ratios,
        "cleaning": {"duplicates_removed": duplicates, "blank_lines_removed": blank_lines},
        "statistics": {"corpus": sentence_stats(list(sentences), labels),
                       **{name: sentence_stats(split, labels) for name, split in splits.items()}},
        "sha256": hashes,
    }
    (output_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return metadata


def main() -> None:
    """Prepare the configured splits and print their sizes."""
    if not RAW_PATH.is_file():
        raise SystemExit("Raw corpus is missing. Run python -m scripts.generate_corpus first.")
    metadata = prepare_dataset(RAW_PATH, PROCESSED, load_config())
    for name in SPLITS:
        print(f"{name}: {metadata['statistics'][name]['sentences']:,} sentences")


if __name__ == "__main__":
    main()
