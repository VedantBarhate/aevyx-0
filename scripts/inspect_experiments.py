"""Print measured validation comparisons and selected checkpoint."""
from experiments.compare_models import read


def main() -> None:
    """Summarize saved Stage 3 comparisons."""
    result = read("final_comparison/results.json")
    for name, row in result["models"].items():
        metrics = row["validation"]
        print(f"{name:14} loss {metrics['loss']:.6f}  accuracy {metrics['accuracy']:.2%}  "
              f"perplexity {metrics['perplexity']:.4f}")
    selected = result["models"][result["selected"]]
    print(selected["checkpoint"], selected["checkpoint_sha256"])
    print(result["checks"])


if __name__ == "__main__":
    main()
