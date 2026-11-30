"""Demonstrate character IDs and explicit sentence boundaries."""

from aevyx.tokenizer import CharacterTokenizer
from scripts.prepare_dataset import PROCESSED


def main() -> None:
    """Show the saved tokenizer's round trip with and without boundary labels."""
    path = PROCESSED / "tokenizer.json"
    if not path.is_file():
        raise SystemExit("Run python -m scripts.prepare_dataset to create the tokenizer vocabulary.")
    tokenizer = CharacterTokenizer.load(path)
    original = "the sky is blue."
    encoded = tokenizer.encode(original, add_bos=True, add_eos=True)
    print(f"Original: {original}")
    print(f"Encoded: {encoded}")
    print(f"Decoded: {tokenizer.decode(encoded)}")
    print(f"With special tokens: {tokenizer.decode(encoded, skip_special_tokens=False)}")
    print(f"BOS ID: {tokenizer.bos_id}; EOS ID: {tokenizer.eos_id}")


if __name__ == "__main__":
    main()
