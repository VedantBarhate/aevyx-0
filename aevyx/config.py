"""Load and validate the central project configuration."""

import math
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "aevyx0.yaml"
SPLITS = ("train", "validation", "test")
_STAGE2_DEFAULTS = {
    "model": dict(activation_coefficient=0.125, embedding_std=0.1, linear_gain=1.0, dropout=0),
    "training": dict(weight_decay=0.01, gradient_clip_norm=1.0, epochs=10,
                     early_stopping_patience=3, minimum_improvement=0.0001,
                     smoke_epochs=2, smoke_training_windows=2048, smoke_validation_windows=1024),
}
_SCHEMA = {
    "project": dict(name=str, model_name=str),
    "model": dict(
        architecture=str, vocab_size=int, context_length=int, embedding_dim=int,
        attention_heads=int, transformer_blocks=int, feed_forward_dim=int,
        positional_embeddings=str, attention=str, activation=str, layer_norm=bool,
        residual_connections=bool, linear_biases=bool, weight_tying=bool,
        expected_parameters=int, future_encryption=str,
    ),
    "tokenizer": dict(vocab_size=int),
    "corpus": dict(name=str, version=str, target_size=int),
    "dataset": dict(splits=dict, stride=int),
    "training": dict(device=str, optimizer=str, loss=str, learning_rate=(int, float),
                     batch_size=int, cpu_threads=int),
    "reproducibility": dict(seed=int),
}


def load_config(path: str | Path = DEFAULT_CONFIG) -> dict[str, Any]:
    """Read YAML and raise ValueError with the offending field or file."""
    try:
        config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ValueError(f"Cannot read configuration {path}: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError("Configuration must be a mapping")
    if config.get("extends") == "aevyx0" and Path(path).resolve() != DEFAULT_CONFIG.resolve():
        config.pop("extends")
        if set(config) - {"model", "training", "reproducibility"} or any(
            not isinstance(value, dict) for value in config.values()
        ):
            raise ValueError("Invalid Aevyx-0 configuration overlay")
        base = load_config(DEFAULT_CONFIG)
        config = {key: value | config.get(key, {}) for key, value in base.items()}
    for section, fields in _SCHEMA.items():
        values = config.get(section)
        if not isinstance(values, dict):
            raise ValueError(f"{section} must be a mapping")
        for field, expected in fields.items():
            value = values.get(field)
            types = expected if isinstance(expected, tuple) else (expected,)
            label = f"{section}.{field}"
            if type(value) not in types:
                names = " or ".join(kind.__name__ for kind in types)
                raise ValueError(f"{label} must be {names}")
            if isinstance(value, str) and not value.strip():
                raise ValueError(f"{label} must not be empty")
            if type(value) in (int, float):
                minimum = 0 if label == "reproducibility.seed" else 1
                if label == "training.learning_rate":
                    if not 0 < value < math.inf:
                        raise ValueError(f"{label} must be positive and finite")
                elif value < minimum:
                    raise ValueError(f"{label} must be at least {minimum}")

    for section, defaults in _STAGE2_DEFAULTS.items():
        for key, default in defaults.items():
            value = config[section].setdefault(key, default)
            if key == "dropout":
                valid = type(value) in (int, float) and value == 0
            elif type(default) is int:
                valid = type(value) is int and value >= 1
            else:
                valid = type(value) in (int, float) and math.isfinite(value)
                if key in {"embedding_std", "linear_gain", "gradient_clip_norm"}:
                    valid = valid and value > 0
                elif key != "activation_coefficient":
                    valid = valid and value >= 0
            if not valid:
                raise ValueError(f"Invalid value for {section}.{key}: {value!r}")

    vocab = config["tokenizer"]["vocab_size"]
    model = config["model"]
    if vocab != model["vocab_size"]:
        raise ValueError("Model and tokenizer vocabulary sizes must agree")
    if vocab != 32:
        raise ValueError("The fixed tokenizer vocabulary must contain 32 symbols")
    if model["embedding_dim"] % model["attention_heads"]:
        raise ValueError("model.embedding_dim must be divisible by model.attention_heads")
    if config["training"]["device"] != "cpu":
        raise ValueError("training.device must be cpu")
    ratios = config["dataset"]["splits"]
    if set(ratios) != set(SPLITS):
        raise ValueError("dataset.splits must specify train, validation and test")
    if any(type(value) not in (int, float) or not 0 < value < 1 for value in ratios.values()):
        raise ValueError("Split ratios must each be between zero and one")
    if not math.isclose(sum(ratios.values()), 1, rel_tol=0, abs_tol=1e-9):
        raise ValueError("Split ratios must sum to one")
    return config
