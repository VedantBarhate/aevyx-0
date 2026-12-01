"""Compare the lowered word circuit with all frozen natural integer references."""

import json

from aevyx.crypto.integer_backend.arithmetic import Arithmetic
from aevyx.crypto.integer_backend.encrypted_model import forward_words, select_words
from aevyx.crypto.integer_backend.model import embeddings, forward
from aevyx.crypto.integer_selection import ELIGIBLE, bits, decode
from experiments.crypto.integer_width_analysis import FIXTURES, ROOT, save
from experiments.crypto.stage74 import load


def verify():
    model = load()
    all_limits = json.loads((ROOT / "bounds.json").read_text())

    def unexpected(*args):
        raise AssertionError("Plaintext verification encountered a non-bit value")

    arithmetic = Arithmetic(unexpected, unexpected)

    def check(name, tokens):
        x = embeddings(model, tokens)
        limits = all_limits[str(len(x))]
        input_width = limits["embedding"]["signed_width"]
        words = [[bits(value, input_width) for value in row] for row in x]
        logits = forward_words(model, words, limits, arithmetic)
        expected = forward(model, x)
        decoded = [decode(word, signed=True) for word in logits]
        if decoded != expected:
            raise ValueError(f"Word circuit logit mismatch on {name}")
        score, identity = select_words(logits, arithmetic)
        winner = max(ELIGIBLE, key=lambda i: (expected[i], -i))
        if decode(identity) != winner or decode(score, signed=True) != expected[winner]:
            raise ValueError(f"Word circuit selector mismatch on {name}")
        return winner

    fixtures = [
        row for row in json.loads(FIXTURES.read_text()) if row["group"] == "natural"
    ]
    rows = []
    for fixture in fixtures:
        tokens = fixture["context"]
        winner = check(fixture["id"], tokens)
        rows.append(
            dict(
                fixture=fixture["id"],
                length=len(tokens),
                exact_logits=True,
                exact_winner=True,
                float64_agreement=winner == fixture["expected"],
            )
        )
    save(ROOT / "word_equivalence.json", rows)

    source = next(
        fixture["context"] for fixture in fixtures if len(fixture["context"]) == 16
    )
    coverage = {}
    for length in range(1, 17):
        check(f"frozen-prefix-{length}", source[:length])
        coverage[length] = {"exact_logits": True, "exact_winner": True}
    save(ROOT / "context_coverage.json", coverage)


if __name__ == "__main__":
    verify()
