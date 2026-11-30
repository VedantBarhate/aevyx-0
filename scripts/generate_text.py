"""Generate a greedy continuation with a local Aevyx-0 checkpoint."""
import argparse
from pathlib import Path

import torch

from aevyx.checkpoint import CHECKPOINTS, load_checkpoint
from aevyx.config import DEFAULT_CONFIG, load_config
from aevyx.generation import Decoding, generate_text
from aevyx.tokenizer import CharacterTokenizer


def main() -> None:
    """Load compatible CPU weights and print the normalized prompt and continuation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINTS / "aevyx0_best.pt")
    parser.add_argument("--prompt", default="")
    parser.add_argument("--max-new-tokens", type=int, default=24)
    parser.add_argument("--strategy", choices=("greedy", "sample"))
    parser.add_argument("--temperature", type=float)
    parser.add_argument("--top-k", type=int)
    parser.add_argument("--top-p", type=float)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--context-limit", type=int)
    args = parser.parse_args()
    config = load_config(args.config)
    torch.set_num_threads(config["training"]["cpu_threads"])
    model, _ = load_checkpoint(args.checkpoint, config["model"])
    strategy = args.strategy or ("sample" if any(
        value is not None for value in (args.temperature, args.top_k, args.top_p)
    ) else "greedy")
    policy = Decoding(strategy, 1.0 if args.temperature is None else args.temperature,
                      args.top_k, args.top_p, args.seed)
    print(generate_text(model, CharacterTokenizer(), args.prompt, args.max_new_tokens,
                        policy=policy, context_limit=args.context_limit))


if __name__ == "__main__":
    main()
