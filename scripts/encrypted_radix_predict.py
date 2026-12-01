"""Report the native radix gate and compare trusted references for a prompt."""

import argparse
import json

from aevyx.crypto.integer_backend.model import embeddings, forward
from aevyx.crypto.integer_selection import ELIGIBLE
from aevyx.tokenizer import CharacterTokenizer
from experiments.crypto.stage74 import load
from experiments.crypto.stage75 import ROOT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--verify-reference", action="store_true")
    args = parser.parse_args()
    model = load()
    tokens = CharacterTokenizer().encode(args.prompt, add_bos=True)[-16:]
    report_path = ROOT / "public_affine_results.json"
    evidence = json.loads(report_path.read_text()) if report_path.exists() else {}
    print("AEVYX-0I RADIX ENCRYPTED INFERENCE")
    print("Backend: TFHE-rs 1.4.3")
    print("Frozen model: Aevyx-0R")
    print(f"Fractional precision: {model['fractional']}")
    print("Security configuration: V1_4_PARAM_MESSAGE_2_CARRY_2_KS_PBS_TUNIFORM_2M128")
    print(f"Context length: {len(tokens)}")
    if evidence.get("exact"):
        print("Public-only evaluator: verified frozen query projection")
        print(f"Frozen query evaluation: {evidence['evaluation_seconds']:.2f} s")
    else:
        print(
            "Public-only evaluator: no verified result in the local evidence directory"
        )
    print("Encrypted transformer: gated by measured radix arithmetic cost")
    print("Integrated encrypted selection: unverified")
    print("Final decrypted token: unavailable")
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
    print("Intermediate client decryptions: 0 (no native full prediction was launched)")
    print("Full native evaluation duration and peak memory: unavailable")
    print("Result: gated")


if __name__ == "__main__":
    main()
