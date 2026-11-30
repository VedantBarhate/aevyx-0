"""Fixed-prompt evaluation for plaintext generation policies."""
import re
from statistics import mean
from typing import Any

from aevyx.generation import Decoding, generate
from aevyx.tokenizer import CharacterTokenizer
from scripts.prepare_dataset import PROCESSED

FAMILIAR = ("the sky is", "the sun", "the cat", "the dog", "a bird", "the girl",
            "the boy", "the king", "the cup", "the red", "in the garden", "the baker")
OUTSIDE = ("the queen", "once upon", "do robots dream", "why is the sky blue")


def prompts() -> list[dict[str, Any]]:
    """Fix prompts and choose eight distinct validation sentence prefixes."""
    rows = [dict(prompt=value, group=group, reference=None) for group, values in
            (("familiar", FAMILIAR), ("outside", OUTSIDE)) for value in values]
    used = {row["prompt"] for row in rows}
    sentences = (PROCESSED / "validation.txt").read_text(encoding="utf-8").splitlines()
    for sentence in sentences[::53]:
        prefix = " ".join(sentence.split()[:3])
        if prefix not in used and len(prefix) < len(sentence):
            rows.append(dict(prompt=prefix, group="validation", reference=sentence[len(prefix):]))
            used.add(prefix)
        if len(rows) == len(FAMILIAR) + len(OUTSIDE) + 8:
            break
    return rows


def edit_distance(left: str, right: str) -> int:
    """Compute unit-cost character edit distance."""
    row = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        next_row = [i]
        for j, b in enumerate(right, 1):
            next_row.append(min(next_row[-1] + 1, row[j] + 1, row[j - 1] + (a != b)))
        row = next_row
    return row[-1]


def quality(rows: list[dict], lexicon: set[str], training_sentences: set[str]) -> dict[str, Any]:
    """Summarize continuation-level quality with pooled counting denominators."""
    suffixes = [row["suffix"] for row in rows]
    words = [re.findall(r"[a-z]+", suffix) for suffix in suffixes]
    all_words = [word for sentence in words for word in sentence]
    references = [row for row in rows if row["reference"] is not None]
    distinct = {}
    for n in (1, 2, 3):
        grams = [s[i:i+n] for s in suffixes for i in range(len(s) - n + 1)]
        distinct[str(n)] = len(set(grams)) / max(len(grams), 1)
    return dict(
        count=len(rows), eos_rate=mean(row["eos"] for row in rows),
        punctuation_rate=mean(s.rstrip().endswith((".", "?")) for s in suffixes),
        mean_length=mean(map(len, suffixes)),
        known_word_ratio=sum(w in lexicon for w in all_words) / max(len(all_words), 1),
        repeated_character_rate=sum(a == b for s in suffixes for a, b in zip(s, s[1:])) /
        max(sum(max(len(s)-1, 0) for s in suffixes), 1),
        repeated_word_rate=sum(a == b for ws in words for a, b in zip(ws, ws[1:])) /
        max(sum(max(len(ws)-1, 0) for ws in words), 1),
        distinct_character_ngrams=distinct,
        exact_match=mean(row["suffix"] == row["reference"] for row in references) if references else None,
        mean_edit_distance=mean(edit_distance(row["suffix"], row["reference"])
                                for row in references) if references else None,
        training_duplication_rate=mean(row["output"].strip() in training_sentences for row in rows),
    )


def evaluate_generation(model, protocol: dict, *, greedy_only: bool = False) -> dict[str, Any]:
    """Run the complete prompt grid while saving every raw completion."""
    definitions = [("greedy", {})]
    if not greedy_only:
        definitions.extend((f"temperature-{t}", {"temperature": t}) for t in (.5, .8, 1.))
        definitions.extend((f"top-k-{k}", {"temperature": .8, "top_k": k}) for k in (3, 5))
        definitions.extend((f"top-p-{p}", {"temperature": .8, "top_p": p}) for p in (.8, .95))
    training = set((PROCESSED / "train.txt").read_text(encoding="utf-8").splitlines())
    lexicon = set(re.findall(r"[a-z]+", " ".join(training)))
    tokenizer = CharacterTokenizer()
    cases = prompts()
    results = {}
    for name, options in definitions:
        rows = []
        for seed in ([42] if name == "greedy" else protocol["sampling_seeds"]):
            policy = Decoding("greedy" if name == "greedy" else "sample", seed=seed, **options)
            for case in cases:
                output, suffix, eos = generate(model, tokenizer, case["prompt"],
                                               protocol["max_new_tokens"], policy=policy)
                rows.append(dict(**case, output=output, suffix=suffix, eos=eos, seed=seed))
        results[name] = dict(options=options, metrics=quality(rows, lexicon, training), samples=rows)
    return results
