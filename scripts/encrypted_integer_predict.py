"""Show current Aevyx-0I verification status for a prompt."""

import argparse

from aevyx.crypto.integer_backend.model import embeddings, forward
from aevyx.crypto.integer_selection import ELIGIBLE
from aevyx.tokenizer import CharacterTokenizer
from experiments.crypto.stage74 import load


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--verify-reference", action="store_true")
    args = parser.parse_args()
    model = load()
    tokenizer = CharacterTokenizer()
    tokens = tokenizer.encode(args.prompt, add_bos=True)[-16:]
    print("AEVYX-0I ENCRYPTED INTEGER INFERENCE")
    print("Frozen model: Aevyx-0R")
    print(f"Fractional precision: {model['fractional']}")
    print(f"Context length: {len(tokens)}")
    print(
        "Public-only evaluator: Stage 7.3 selector and Stage 7.4 query-lane experiments only"
    )
    print("Encrypted transformer: gated on measured circuit cost")
    print("Integrated encrypted vocabulary selection: unverified")
    print("Client-decrypted final token: unavailable")
    if args.verify_reference:
        from aevyx.crypto.weights import embeddings as float_embeddings
        from aevyx.crypto.weights import load_bundle, reference

        integers = forward(model, embeddings(model, tokens))
        floats = reference(
            float_embeddings(args.prompt, load_bundle("client")),
            load_bundle("original"),
        )
        print(
            f"Integer reference token: {max(ELIGIBLE, key=lambda i: (integers[i], -i))}"
        )
        print(
            f"Float64 reference token: {max(ELIGIBLE, key=lambda i: (floats[i], -i))}"
        )
    print(
        "Intermediate client decryptions: 0 (encrypted forward pass was not launched)"
    )
    print("Encrypted inference runtime and peak memory: unmeasured")
    print("Result: gated")


if __name__ == "__main__":
    main()
