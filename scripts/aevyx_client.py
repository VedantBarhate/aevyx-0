"""Inspect Stage 9 capabilities or generate via the trusted local client."""

import argparse
import json
from pathlib import Path

from aevyx.config import ROOT
from aevyx.research_client import ResearchClient, private_generate
from aevyx.research_wire import TFHE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--token-file", type=Path, default=ROOT / "runs/stage_09/access-token")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("capabilities")
    commands.add_parser("diagnose-autonomous", help="Run the public-trivial frozen fixture")
    for action in ("job-status", "cancel"):
        job = commands.add_parser(action)
        job.add_argument("session")
        job.add_argument("job")
    generation = commands.add_parser("generate")
    generation.add_argument("--mode", choices=["private_ckks", TFHE], required=True)
    generation.add_argument("--prompt", required=True)
    generation.add_argument("--max-new-tokens", type=int, default=1)
    generation.add_argument("--verify-reference", action="store_true")
    generation.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    if args.command == "generate" and args.mode == TFHE:
        from aevyx.crypto.generation_state import GenerationState
        from experiments.crypto.stage08 import MODEL_HASH, fixture
        from experiments.crypto.stage74 import load

        if len(args.prompt) > 4096 or not 1 <= args.max_new_tokens <= 3:
            parser.error("Expected at most 4096 prompt characters and 1 to 3 tokens")
        state = GenerationState.start(args.prompt, args.max_new_tokens)
        model = load()
        rows = [model["tensors"]["tokens"][token] for token in state.context]
        result = {"mode": TFHE, "status": "preparation_only", "context_rows": len(state.context),
                  "model": MODEL_HASH, "embedding_coordinates": sum(map(len, rows)),
                  "max_new_tokens": args.max_new_tokens, "private_multi_token_verified": False}
        if args.verify_reference:
            result["trusted_reference"] = fixture(model, state.context, args.max_new_tokens)["integer"]
    else:
        with ResearchClient(args.url, args.token_file.read_text(encoding="utf-8").strip()) as api:
            if args.command == "capabilities":
                result = api.capabilities()
            elif args.command == "diagnose-autonomous":
                from experiments.crypto.stage09_smoke import tfhe_smoke

                result = tfhe_smoke(api)
            elif args.command in {"job-status", "cancel"}:
                result = api.job(args.session, args.job, cancel=args.command == "cancel")
            else:
                if args.prepare_only:
                    parser.error("--prepare-only is available for autonomous_tfhe")
                result = private_generate(api, args.prompt, args.max_new_tokens,
                                          verify=args.verify_reference)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
