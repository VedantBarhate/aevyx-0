"""Run one encrypted prediction using a separate public evaluator."""

import argparse
import json
from time import perf_counter

import numpy as np

from aevyx.crypto.client import Client
from aevyx.crypto.protocol import Session
from aevyx.crypto.weights import DIRECTORY, embeddings, load_bundle, reference
from aevyx.tokenizer import CharacterTokenizer
from experiments.crypto.stage5 import prediction, profiles, save


def main() -> None:
    """Prepare client embeddings, decrypt final logits locally, and stop."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", default="the sky is")
    parser.add_argument("--profile", default="extended_precision")
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((DIRECTORY / "manifest.json").read_text(encoding="utf-8"))
    bundle = load_bundle("client")
    original = load_bundle("original")
    if args.benchmark:
        import torch
        from aevyx.checkpoint import load_checkpoint
        from aevyx.config import load_config
        from experiments.crypto.model_fixtures import CHECKPOINT

        torch.set_num_threads(4)
        reference_model, _ = load_checkpoint(CHECKPOINT, load_config()["model"])
        reference_model.double().eval()
    client = Client(profiles()[args.profile])
    rows = []
    with Session(client, manifest["files"]["evaluator"]) as server:
        prompts = (
            [args.prompt]
            if not args.benchmark
            else ["the quick brown fox"[: n - 1] for n in (1, 4, 8, 12, 16)]
        )
        for prompt in prompts:
            preparation = {}
            x = embeddings(prompt, bundle, timing=preparation)
            times = []
            for _ in range(15):
                start = perf_counter()
                expected = reference(x, original)
                times.append(perf_counter() - start)
            torch_times = []
            if args.benchmark:
                tensor = torch.from_numpy(x[None])
                with torch.inference_mode():
                    for i in range(18):
                        start = perf_counter()
                        reference_model.forward_last_embeddings(tensor)
                        elapsed = perf_counter() - start
                        if i >= 3:
                            torch_times.append(elapsed)
            for _ in range(3 if args.benchmark and len(x) == 1 else 1):
                row = prediction(server, client, x, expected)
                rows.append(
                    row
                    | preparation
                    | dict(
                        context=len(x),
                        plaintext_seconds=float(np.median(times)),
                        torch_plaintext_seconds=(
                            float(np.median(torch_times)) if torch_times else None
                        ),
                        worker_pid=server.setup["pid"],
                    )
                )
                save(
                    "persistent" if args.benchmark else "demo",
                    dict(
                        profile=args.profile,
                        setup=server.setup,
                        key_setup=client.setup_seconds,
                        peak=server.peak,
                        rows=rows,
                    ),
                )
                if not args.benchmark:
                    token = row["actual"]
                    print(f"Cryptographic profile: {args.profile}")
                    print(f"Context length: {len(x)}")
                    print(
                        f"Predicted token: {CharacterTokenizer().decode([token], False)!r}"
                    )


if __name__ == "__main__":
    main()
