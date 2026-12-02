"""Run the frozen Aevyx model from a trusted terminal."""

import argparse

from playground.inference import LIMITS, MODES, TOKEN_FILE, URL, run
from playground.model_loader import load_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES)
    parser.add_argument("--prompt")
    parser.add_argument("--max-new-tokens", type=int)
    parser.add_argument("--verify-reference", action="store_true")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--public-trivial", action="store_true")
    parser.add_argument("--url", default=URL)
    parser.add_argument("--token-file", type=type(TOKEN_FILE), default=TOKEN_FILE)
    args = parser.parse_args()
    interactive = args.mode is None and args.prompt is None and args.max_new_tokens is None and not args.public_trivial
    try:
        mode = (input("Mode [plaintext/ckks/tfhe, default plaintext]: ").strip() or "plaintext"
                if interactive else args.mode or "plaintext")
        defaults = {"plaintext": 20, "ckks": 1, "tfhe": 2}
        if mode not in LIMITS:
            raise ValueError("Choose plaintext, ckks or tfhe.")
        if args.prepare_only and (mode != "tfhe" or args.public_trivial):
            raise ValueError("--prepare-only is for TFHE preparation without a diagnostic.")
        prompt = input("Prompt: ") if interactive else (
            args.prompt if args.prompt is not None else ("the cat" if mode != "tfhe" else "")
        )
        steps = (int(input(f"Maximum new tokens [{defaults[mode]}]: ") or defaults[mode])
                 if interactive else (defaults[mode] if args.max_new_tokens is None else args.max_new_tokens))
        verify = args.verify_reference or (
            interactive and mode != "plaintext" and input("Compare trusted reference? [y/N]: ").lower() == "y"
        )
        loaded = load_model()
        result = run(mode, prompt, steps, loaded=loaded, verify=verify, diagnostic=args.public_trivial,
                     url=args.url, token_file=args.token_file)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"AEVYX: {exc}\n")
    except (KeyboardInterrupt, EOFError):
        parser.exit(130, "AEVYX: cancelled.\n")
    _, info = loaded
    print("AEVYX MODEL DEMONSTRATION")
    print(f"Model: {result['model']}\nCheckpoint: {info['path']}\nParameter count: {info['parameters']:,}")
    print(f"Execution mode: {MODES[mode]}\nVerification status: {result['classification']}")
    print(f"Input prompt: {result['prompt']!r}")
    if "continuation" in result:
        print(f"Generated continuation: {result['continuation']!r}\nGenerated token IDs: {result['token_ids']}")
    if "trusted_reference" in result:
        print(f"Trusted reference: {result['trusted_reference']}")
    for index, step in enumerate(result["steps"], 1):
        if "comparison" in step:
            comparison = step["comparison"]
            print(f"Step {index} same-history error: MAE {comparison['mae']:.6g}, "
                  f"maximum {comparison['max_error']:.6g}, winner agrees {comparison['winner_agrees']}")
    print(f"Total runtime: {result['metrics']['total_seconds']:.3f} s")
    print(f"Tokens generated: {result['metrics']['completed_tokens']}\nResult status: {result.get('stop_reason', result['classification'])}")


if __name__ == "__main__":
    main()
