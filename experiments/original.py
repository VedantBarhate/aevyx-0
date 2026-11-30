"""Characterize the preserved checkpoint before training research variants."""
from aevyx.generation import generate
from aevyx.tokenizer import CharacterTokenizer
from benchmarks.plaintext_inference import benchmark
from experiments.analyze_ranges import characterize
from experiments.evaluate_context import evaluate_context
from experiments.evaluate_generation import evaluate_generation
from experiments.protocol import ORIGINAL, context, load_research_model, record, settings
from training.evaluate import evaluate


def main() -> None:
    """Write original validation, generation, ranges and latency artifacts."""
    _, loader, digest = context()
    protocol = settings()
    model = load_research_model(ORIGINAL)
    record("original/validation.json", evaluate(model, loader), digest, ORIGINAL)
    record("original/ranges.json", characterize(model, loader, protocol), digest, ORIGINAL)
    results = evaluate_context(model, loader, protocol["contexts"])
    tokenizer = CharacterTokenizer()
    for size in (1, 4, 8, 16):
        results[str(size)]["samples"] = {
            prompt: generate(model, tokenizer, prompt, 64, context_limit=size)[0]
            for prompt in ("the cat", "once upon")
        }
    record("context/original.json", {"contexts": results}, digest, ORIGINAL)
    record("original/generation.json", {"strategies": evaluate_generation(model, protocol, greedy_only=True)},
           digest, ORIGINAL)
    record("original/benchmark.json", benchmark(model), digest, ORIGINAL)
    print("Original checkpoint characterization saved.", flush=True)


if __name__ == "__main__":
    main()
