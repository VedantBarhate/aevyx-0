"""Generate a greedy continuation with a local Aevyx-0 checkpoint."""
import argparse
from pathlib import Path

import torch

from aevyx.checkpoint import CHECKPOINTS, load_checkpoint
from aevyx.config import DEFAULT_CONFIG, load_config
from aevyx.generation import generate_text
from aevyx.tokenizer import CharacterTokenizer


def main() -> None:
    """Load compatible CPU weights and print the normalized prompt and continuation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINTS / "aevyx0_best.pt")
    parser.add_argument("--prompt", default="")
    parser.add_argument("--max-new-tokens", type=int, default=24)
    args = parser.parse_args()
    config = load_config(args.config)
    torch.set_num_threads(config["training"]["cpu_threads"])
    model, _ = load_checkpoint(args.checkpoint, config["model"])
    print(generate_text(model, CharacterTokenizer(), args.prompt, args.max_new_tokens))


if __name__ == "__main__":
    main()
