"""Generate Aevyx-Corpus-0 from curated, compatible template groups."""

import random
from itertools import product
from pathlib import Path

from aevyx.config import ROOT, load_config
from aevyx.tokenizer import CharacterTokenizer

RAW_PATH = ROOT / "data" / "raw" / "aevyx_corpus_0.txt"

# Each row fixes the action and restricts its nouns and modifiers.
_RULES = (
    ("animals", "movement", "the {0} {1} {2}.",
     "cat|dog|rabbit|squirrel|fox|mouse|goat|lamb|pony|deer",
     "runs|trots|walks|pauses|waits|rests|wanders|plays",
     "in the garden|near the fence|beside the tree|by the gate|on the path|across the field|under the trees|near the barn|at dawn|before sunset|in the shade|after breakfast"),
    ("animals", "feeding", "the {0} eats {1} {2}.",
     "rabbit|goat|lamb|pony|deer",
     "grass|clover|hay",
     "near the fence|beside the tree|by the gate|in the field|at dawn|before sunset|in the shade|in the morning"),
    ("nature", "weather", "the {0} {1} {2}.",
     "rain|drizzle|mist|fog",
     "returns|arrives|lingers|falls",
     "at dawn|before noon|near sunset|after dark|over the valley|in the meadow|by the river|on the coast|in the hills|around the lake|near the village|overnight"),
    ("people", "reading", "the {0} reads {1} {2}.",
     "girl|boy|child|teacher|student|parent|mother|father|sister|brother",
     "a book|a letter|a poem|a story|a note|the news",
     "by the window|at the table|in the kitchen|on the porch|in the library|after lunch|before bed|before class|in the morning|by the fire|on the train|in the park"),
    ("household", "placement", "the {0} sets {1} {2}.",
     "girl|boy|child|teacher|student|parent|mother|father|sister|brother",
     "the cup|the bowl|the plate|the glass|the mug|the spoon|the jar|the tray",
     "on the table|on the counter|on the shelf|beside the sink|near the kettle|by the window|on the bench|on the desk|near the bread|on the mat|by the plate|beside the bowl"),
    ("colors", "description", "the {0} {1} is {2}.",
     "red|blue|green|yellow|white|gray|brown|black|pink|purple|orange",
     "cup|bowl|plate|mug|bag|hat|coat|scarf|box|chair|bench|door",
     "clean|small|large|old|new|bright|dull|dusty|wet|dry|warm|cold"),
    ("locations", "routes", "the {0} leads from {1} to {2}.",
     "path|trail|road|lane",
     "the school|the farm|the market|the church|the mill|the library|the orchard|the barn|the park|the station|the inn|the bakery",
     "the hill|the lake|the river|the bridge|the coast|the valley|the woods|the beach|the meadow|the village|the harbor|the garden"),
    ("food", "serving", "the {0} serves {1} with {2}.",
     "cook|chef|baker|parent|mother|father|host|teacher",
     "bread|rolls|toast|crackers|biscuits",
     "butter|cheese|jam|honey|soup|fruit|milk|tea"),
    ("stories", "sequence", "after {0}, the {1} {2}.",
     "breakfast|lunch|dinner|class|school|work",
     "girl|boy|student|parent|mother|father|sister|brother",
     "walks home|opens a book|visits a friend|writes a note|rests by the window|waters the plants|tidies the room|washes a cup|takes a walk|feeds the cat|plays a game|reads a story|packs a bag|sits by the fire|looks at the sky|checks the clock"),
    ("stories", "return", "the {0} leaves {1} and {2}.",
     "girl|boy|teacher|student|parent|mother|father|sister|brother|baker",
     "the shop|the library|the market|the station|the school|the park|the bakery|the farm",
     "walks home|heads to the bus|takes the long way home|calls a friend|stops to rest|looks at the sky|waits for a ride|crosses the street|opens an umbrella|checks the time|puts on a coat|ties a shoe"),
)
_EXAMPLES = {
    "the sky is blue.": "nature",
    "the sun rises in the east.": "nature",
    "the cat drinks milk.": "animals",
    "the dog runs in the garden.": "animals",
    "a bird flies in the sky.": "animals",
    "the girl reads a book.": "people",
    "the boy plays with a ball.": "people",
    "the king lives in a castle.": "people",
    "a rabbit hides under a tree.": "animals",
    "the moon shines at night.": "nature",
}


def candidate_labels() -> dict[str, tuple[str, str]]:
    """Map each curated candidate sentence to its category and template."""
    candidates = {}
    for category, template, pattern, *groups in _RULES:
        choices = [group.split("|") for group in groups]
        for words in product(*choices):
            sentence = pattern.format(*words)
            if " by the plate." in sentence and "sets the plate " in sentence:
                continue
            if " beside the bowl." in sentence and "sets the bowl " in sentence:
                continue
            if category == "nature" and words[0] in {"mist", "fog"} and words[1] == "falls":
                continue
            candidates[sentence] = (category, template)
    for sentence, category in _EXAMPLES.items():
        candidates.setdefault(sentence, (category, "examples"))
    return candidates


def generate_corpus(target_size: int, seed: int) -> list[str]:
    """Sample distinct candidates in reproducible order using a local seed."""
    candidates = sorted(candidate_labels())
    if not 1 <= target_size <= len(candidates):
        raise ValueError(f"Requested {target_size} sentences but capacity is {len(candidates)}")
    sentences = random.Random(seed).sample(candidates, target_size)
    tokenizer = CharacterTokenizer()
    for sentence in sentences:
        tokenizer.encode(sentence)
    return sentences


def write_sentences(path: Path, sentences: list[str]) -> None:
    """Write one UTF-8 sentence per line with stable LF line endings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(sentences) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    """Generate the configured raw corpus."""
    config = load_config()
    sentences = generate_corpus(config["corpus"]["target_size"], config["reproducibility"]["seed"])
    write_sentences(RAW_PATH, sentences)
    print(f"Wrote {len(sentences):,} unique sentences to {RAW_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
