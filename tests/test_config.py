import pytest
import yaml

from aevyx.config import load_config


def test_valid_config():
    config = load_config()
    assert config["project"]["model_name"] == "Aevyx-0"
    assert config["reproducibility"]["seed"] == 42
    assert sum(config["dataset"]["splits"].values()) == pytest.approx(1)
    assert config["model"]["vocab_size"] == config["tokenizer"]["vocab_size"] == 32


@pytest.mark.parametrize(("section", "field", "value", "message"), [
    ("corpus", "target_size", None, "corpus.target_size"),
    ("dataset", "splits", {"train": .6, "validation": .1, "test": .1}, "sum to one"),
    ("tokenizer", "vocab_size", 31, "vocabulary sizes must agree"),
    ("dataset", "stride", 0, "dataset.stride"),
    ("training", "learning_rate", float("nan"), "finite"),
])
def test_invalid_config(tmp_path, section, field, value, message):
    config = load_config()
    config[section][field] = value
    path = tmp_path / "invalid.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_config(path)
