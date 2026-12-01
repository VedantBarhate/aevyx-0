"""Check independent greedy reference trajectories against Stage 3 decoding."""

import torch

from aevyx.checkpoint import load_checkpoint
from aevyx.config import load_config
from aevyx.crypto.generation import plaintext, selector
from aevyx.generation import generate_text
from aevyx.tokenizer import CharacterTokenizer
from experiments.crypto.model_fixtures import CHECKPOINT
from experiments.crypto.stage6 import bundles, extended_cases, prepare, save


def main():
    """Verify policy and original weights on every frozen public fixture."""
    torch.set_num_threads(4)
    model, _ = load_checkpoint(CHECKPOINT, load_config()["model"])
    model.double().eval()
    _, weights, decoder = bundles(True)
    rows = []
    for case in prepare() + extended_cases():
        state = plaintext(case["prompt"], case["budget"], weights, decoder, selector())
        prior = generate_text(
            model, CharacterTokenizer(), case["prompt"], case["budget"]
        )
        assert prior == state.prompt + state.continuation, case["id"]
        rows.append(
            dict(
                id=case["id"],
                continuation=state.continuation,
                tokens=state.generated,
                stop=state.stop_reason,
            )
        )
    save("equivalence/plaintext", dict(cases=rows))
    print(
        f"Stage 3 and independent Float64 trajectories matched on {len(rows)} public fixtures."
    )


if __name__ == "__main__":
    main()
