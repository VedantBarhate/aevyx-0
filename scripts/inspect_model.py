"""Inspect Aevyx-0 architecture, parameter sizes and tensor interfaces."""
import argparse
import json
from pathlib import Path

import torch

from aevyx.config import DEFAULT_CONFIG, load_config
from aevyx.model import build_model


def main() -> None:
    """Print configuration, measured shapes and trainable parameter counts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    config = load_config(parser.parse_args().config)
    torch.set_num_threads(config["training"]["cpu_threads"])
    model = build_model(config["model"], seed=config["reproducibility"]["seed"])
    print(json.dumps(model.architecture, indent=2))
    print(model)
    parameters = list(model.named_parameters())
    for name, parameter in parameters:
        print(f"{name}: {parameter.numel()}")
    count = sum(parameter.numel() for _, parameter in parameters if parameter.requires_grad)
    print(f"Trainable parameters: {count}")
    print(f"Raw parameter bytes: {sum(p.numel() * p.element_size() for _, p in parameters)}")
    if count != config["model"]["expected_parameters"]:
        raise SystemExit("Unexpected parameter count")
    ids = torch.zeros(config["training"]["batch_size"], model.context_length, dtype=torch.long)
    with torch.inference_mode():
        embeddings = model.embed(ids)
        print(f"Input {tuple(ids.shape)}, embeddings {tuple(embeddings.shape)}, "
              f"logits {tuple(model.forward_embeddings(embeddings).shape)}, "
              f"last logits {tuple(model.forward_last_embeddings(embeddings).shape)}")


if __name__ == "__main__":
    main()
