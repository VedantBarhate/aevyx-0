"""Inspect generated artifacts and verify split integrity."""

import json
from itertools import combinations

from aevyx.config import SPLITS, load_config
from aevyx.tokenizer import CHARACTERS, CharacterTokenizer
from scripts.generate_corpus import RAW_PATH, candidate_labels
from scripts.prepare_dataset import PROCESSED, file_hash, sentence_stats
from training.dataset import NextCharacterDataset


def main() -> None:
    """Print corpus statistics, dataset examples, and integrity checks."""
    config = load_config()
    metadata_path = PROCESSED / "metadata.json"
    if not metadata_path.is_file():
        raise SystemExit("Run python -m scripts.generate_corpus and python -m scripts.prepare_dataset first.")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    paths = {name: PROCESSED / f"{name}.txt" for name in SPLITS}
    tokenizer_path = PROCESSED / "tokenizer.json"
    tokenizer = CharacterTokenizer.load(tokenizer_path)
    corpus = RAW_PATH.read_text(encoding="utf-8").splitlines()
    labels = candidate_labels()
    stats = sentence_stats(corpus, {sentence: labels.get(sentence, ("uncategorized", "uncategorized"))
                                   for sentence in corpus})
    lengths = stats["sentence_length"]
    frequency = stats["character_frequency"]
    print(f"Corpus: {len(corpus):,} sentences, {stats['characters']:,} characters")
    print(f"Sentence lengths: mean {lengths['mean']:.2f}, min {lengths['min']}, max {lengths['max']}")
    print(f"Character frequency: {dict((char, frequency.get(char, 0)) for char in CHARACTERS)}")
    print(f"Vocabulary coverage: {len(frequency)}/{len(CHARACTERS)} text characters; BOS and EOS in streams")
    print(f"Raw duplicate sentences: {stats['duplicates']}")
    splits = {}
    failed = stats["duplicates"] > 0
    for name, path in paths.items():
        sentences = path.read_text(encoding="utf-8").splitlines()
        splits[name] = set(sentences)
        duplicates = len(sentences) - len(splits[name])
        dataset = NextCharacterDataset(sentences, tokenizer, config["model"]["context_length"],
                                       config["dataset"]["stride"])
        encoded = tokenizer.encode(sentences[0], add_bos=True, add_eos=True)
        inputs, targets = dataset[0]
        print(f"{name}: {len(sentences):,} sentences, {len(dataset):,} windows, {duplicates} duplicates")
        print(f"  Encoded {sentences[0]!r}: {encoded}")
        print(f"  Input {inputs.tolist()} -> target {targets.tolist()}")
        failed |= duplicates > 0
    for left, right in combinations(SPLITS, 2):
        overlap = len(splits[left] & splits[right])
        print(f"{left}/{right} overlap: {overlap}")
        failed |= overlap > 0

    matches_corpus = set.union(*splits.values()) == set(corpus)
    print(f"Split union matches raw corpus: {matches_corpus}")
    failed |= not matches_corpus
    for name, path in {"raw": RAW_PATH, **paths, "tokenizer": tokenizer_path}.items():
        digest = file_hash(path)
        matches = digest == metadata["sha256"][name]
        print(f"SHA-256 {name}: {digest} ({'verified' if matches else 'mismatch'})")
        failed |= not matches
    if failed:
        raise SystemExit("Dataset integrity checks failed. Regenerate and prepare the corpus.")


if __name__ == "__main__":
    main()
