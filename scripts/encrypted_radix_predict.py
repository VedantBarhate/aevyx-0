"""Report the native radix gate and compare trusted references for a prompt."""

import argparse
import json
import os

from aevyx.crypto.integer_backend.model import embeddings, forward
from aevyx.crypto.integer_selection import ELIGIBLE
from aevyx.tokenizer import CharacterTokenizer
from experiments.crypto.stage74 import load
from experiments.crypto.stage75 import ROOT
from experiments.crypto.stage76 import BINARY, ROOT as INTEGRATED_ROOT, execute


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--verify-reference", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--approved-extended", action="store_true")
    parser.add_argument(
        "--profile", choices=("mixed", "batched", "sequential"), default="mixed"
    )
    parser.add_argument("--threads", type=int, choices=(4, 8), default=8)
    args = parser.parse_args()
    if args.run:
        if os.name != "posix":
            parser.error("Use the existing WSL Python environment for native execution")
        args.case, args.binary = "prompt", BINARY
        execute(args)
        return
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
    if (INTEGRATED_ROOT / "prediction-short" / "result.json").exists():
        print("Encrypted transformer: verified on the frozen short context")
    else:
        print("Encrypted transformer: awaiting approved integrated prediction")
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
