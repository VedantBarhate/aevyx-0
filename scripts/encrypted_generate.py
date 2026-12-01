"""Stream client-assisted encrypted generation in the trusted terminal."""

import argparse
import sys

from experiments.crypto.stage6 import execute, settings


def main():
    """Generate locally without writing private prompts or output to disk."""
    config = settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", default="")
    parser.add_argument("--max-new-tokens", type=int, default=config["max_new_tokens"])
    parser.add_argument("--profile", default=config["profile"])
    parser.add_argument(
        "--threads", type=int, choices=(1, 2, 4), default=config["native_threads"]
    )
    parser.add_argument(
        "--strategy",
        choices=("greedy", "sample"),
        default=config["generation_strategy"],
    )
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--top-k", type=int)
    parser.add_argument("--top-p", type=float)
    parser.add_argument("--seed", type=int, default=config["seed"])
    parser.add_argument("--timeout", type=float, default=config["request_timeout"])
    parser.add_argument(
        "--verify-reference", action="store_true", default=config["verify_reference"]
    )
    parser.add_argument(
        "--no-stream", action="store_true", default=not config["stream_output"]
    )
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    def progress(completed, budget, context, elapsed):
        print(
            f"Step {completed + 1}/{budget} | context {context} | "
            f"{elapsed:.1f} s elapsed | {completed} completed",
            file=sys.stderr,
            flush=True,
        )

    print("Initializing public evaluator...", flush=True)
    try:
        (row,) = execute(
            [dict(id="local", prompt=args.prompt, budget=args.max_new_tokens)],
            profile=args.profile,
            threads=args.threads,
            verify=args.verify_reference,
            strategy=args.strategy,
            seed=args.seed,
            temperature=args.temperature,
            top_k=args.top_k,
            top_p=args.top_p,
            timeout=args.timeout,
            emit=None
            if args.no_stream
            else lambda char: print(char, end="", flush=True),
            progress=progress if args.progress else None,
        )
    except KeyboardInterrupt:
        raise SystemExit("Cancelled during session initialization.")
    except (
        ValueError,
        KeyError,
        RuntimeError,
        OSError,
        TimeoutError,
        MemoryError,
    ) as exc:
        # Avoid rendering a setup exception that could quote a private prompt.
        raise SystemExit(
            f"Session initialization failed ({type(exc).__name__})."
        ) from None
    if not args.no_stream:
        print()
    print(f"Continuation: {row['continuation']!r}")
    if row["trajectory"]:
        print(f"Float64 reference: {row['trajectory']['reference']!r}")
        print(f"Exact agreement: {row['trajectory']['exact']}")
        local = sum(step["verification"]["agree"] for step in row["steps"])
        print(f"Local greedy agreement: {local}/{row['successes']}.")
    print(
        f"Stop: {row['stop_reason']}. Tokens: {row['tokens']}. Warm seconds: {row['warm_seconds']:.3f}."
    )
    print(
        f"Worker: {row['worker_pid']}. Evaluator secret key: {row['setup']['has_secret']}."
    )
    rate = 60 * row["visible"] / row["warm_seconds"] if row["warm_seconds"] else 0
    print(
        f"Profile {row['profile']}, {row['threads']} native threads. "
        f"Setup {row['setup_seconds']:.3f} s. Total {row['total_seconds']:.3f} s. "
        f"Warm characters/min: {rate:.2f}. "
        f"Pipe bytes {row['total_wire_bytes']:,}. Worker closed: {row['session_closed']}."
    )
    if args.verbose:
        for i, step in enumerate(row["steps"], 1):
            print(
                f"Step {i}: context {step['context']}, {step['seconds']:.3f} s, native index {step['end_index']}"
            )
    if not row["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
