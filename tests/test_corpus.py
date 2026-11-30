from itertools import combinations

import pytest

from aevyx.config import SPLITS, load_config
from aevyx.tokenizer import CHARACTERS
from scripts.generate_corpus import candidate_labels, generate_corpus, write_sentences
from scripts.prepare_dataset import file_hash, prepare_dataset


def test_corpus():
    sentences = generate_corpus(5000, 42)
    assert len(sentences) == len(set(sentences)) == 5000
    assert sentences == generate_corpus(5000, 42)
    assert sentences != generate_corpus(5000, 43)
    assert set("".join(sentences)) <= set(CHARACTERS)
    assert set(sentences) <= candidate_labels().keys()
    with pytest.raises(ValueError, match="capacity"):
        generate_corpus(len(candidate_labels()) + 1, 42)


def test_reproducible_splits(tmp_path):
    config = load_config()
    first, second = tmp_path / "first", tmp_path / "second"
    raw = first / "raw.txt"
    same_raw = second / "raw.txt"
    write_sentences(raw, generate_corpus(5000, 42))
    write_sentences(same_raw, generate_corpus(5000, 42))
    metadata = prepare_dataset(raw, first, config)
    assert metadata == prepare_dataset(same_raw, second, config)
    for filename in ["raw.txt", "tokenizer.json", "metadata.json", *(f"{name}.txt" for name in SPLITS)]:
        assert file_hash(first / filename) == file_hash(second / filename)
    split_sets = []
    for name, count in zip(SPLITS, (4000, 500, 500), strict=True):
        sentences = (first / f"{name}.txt").read_text(encoding="utf-8").splitlines()
        assert len(sentences) == len(set(sentences)) == count
        assert metadata["statistics"][name]["categories"].keys() == metadata["statistics"]["corpus"]["categories"].keys()
        split_sets.append(set(sentences))
    assert all(not left & right for left, right in combinations(split_sets, 2))
    assert set.union(*split_sets) == set(raw.read_text(encoding="utf-8").splitlines())


def test_cleaning(tmp_path):
    config = load_config()
    config["corpus"]["target_size"] = 10
    raw = tmp_path / "raw.txt"
    sentences = generate_corpus(10, 42)
    write_sentences(raw, [*sentences, "", "  " + sentences[0].upper()])
    summary = prepare_dataset(raw, tmp_path / "processed", config)
    assert summary["cleaning"] == {"duplicates_removed": 1, "blank_lines_removed": 1}
    write_sentences(raw, [*sentences, "bad!"])
    with pytest.raises(ValueError, match="line 11.*Unsupported"):
        prepare_dataset(raw, tmp_path / "invalid", config)
