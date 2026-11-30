"""Render optional standalone figures from saved Stage 3 measurements."""
import json

from experiments.protocol import RUNS


def main() -> None:
    """Write context and range-quality plots with the existing matplotlib installation."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise SystemExit("Install matplotlib in your plotting environment to render these figures.") from exc

    context = json.loads((RUNS / "context/original.json").read_text(encoding="utf-8"))["contexts"]
    lengths = [int(length) for length in context]
    output = RUNS / "figures"
    output.mkdir(exist_ok=True)
    fig, axis = plt.subplots(figsize=(7, 4), layout="constrained")
    axis.plot(lengths, [row["loss"] for row in context.values()], "o-", color="#17625d")
    axis.set(xticks=lengths, xlabel="Supplied context (tokens)",
             ylabel="Cross-entropy (nats)", title="Aevyx-0 on identical validation targets")
    axis.grid(axis="y", alpha=.25)
    fig.savefig(output / "context.png", dpi=180)
    plt.close(fig)

    final = RUNS / "final_comparison/results.json"
    if final.exists():
        models = json.loads(final.read_text(encoding="utf-8"))["models"]
        fig, axis = plt.subplots(figsize=(7, 4), layout="constrained")
        for key, label, color, offset in (
            ("original", "Aevyx-0", "#17625d", (7, 8)),
            ("range", "Aevyx-0R", "#c15a30", (7, -16)),
            ("conventional", "Aevyx-Ref", "#4c4984", (-8, 8)),
        ):
            row = models[key]
            x = row["fixed_ranges"]["logits"]["percentiles"]["99.9"]
            y = row["validation"]["loss"]
            axis.scatter(x, y, s=50, color=color)
            axis.annotate(label, (x, y), xytext=offset, textcoords="offset points",
                          ha="right" if offset[0] < 0 else "left")
        axis.margins(.18)
        axis.set(xlabel="Sampled absolute-logit p99.9", ylabel="Validation cross-entropy (nats)",
                 title="Observed numerical range and prediction loss")
        axis.grid(alpha=.25)
        fig.savefig(output / "range_quality.png", dpi=180)
        plt.close(fig)


if __name__ == "__main__":
    main()
