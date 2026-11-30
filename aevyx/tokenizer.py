"""Fixed 32-symbol character tokenizer with explicit sequence boundaries."""

import json
import re
import string
from collections.abc import Iterable
from numbers import Integral
from pathlib import Path

CHARACTERS = string.ascii_lowercase + " .,?"
VOCABULARY = (*CHARACTERS, "<BOS>", "<EOS>")
_CHAR_IDS = {character: index for index, character in enumerate(CHARACTERS)}
_LOWERCASE = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)


class CharacterTokenizer:
    """Encode normalized text with a fixed, versioned vocabulary."""

    bos_id = 30
    eos_id = 31
    vocab_size = len(VOCABULARY)

    @staticmethod
    def normalize(text: str) -> str:
        """Lowercase ASCII letters and collapse ASCII whitespace to single spaces."""
        if not isinstance(text, str):
            raise TypeError("Tokenizer input must be a string")
        return re.sub(r"[ \t\n\r\f\v]+", " ", text.translate(_LOWERCASE)).strip(" ")

    def encode(self, text: str, add_bos: bool = False, add_eos: bool = False) -> list[int]:
        """Return token IDs, rejecting unsupported characters after normalization."""
        ids = [self.bos_id] if add_bos else []
        for offset, character in enumerate(self.normalize(text)):
            if character not in _CHAR_IDS:
                raise ValueError(f"Unsupported character {character!r} at normalized offset {offset}")
            ids.append(_CHAR_IDS[character])
        if add_eos:
            ids.append(self.eos_id)
        return ids

    def decode(self, token_ids: Iterable[int], skip_special_tokens: bool = True) -> str:
        """Decode IDs and optionally render boundaries as visible labels."""
        characters = []
        for token in token_ids:
            if isinstance(token, bool) or not isinstance(token, Integral) or not 0 <= token < self.vocab_size:
                raise ValueError(f"Invalid token ID {token!r}; expected an integer from 0 to 31")
            if not skip_special_tokens or token < self.bos_id:
                characters.append(VOCABULARY[token])
        return "".join(characters)

    def save(self, path: str | Path) -> None:
        """Write the version and vocabulary in token ID order."""
        with Path(path).open("w", encoding="utf-8", newline="\n") as output:
            json.dump({"version": 1, "id_to_token": list(VOCABULARY)}, output, indent=2)
            output.write("\n")

    @classmethod
    def load(cls, path: str | Path) -> "CharacterTokenizer":
        """Load a serialized vocabulary and verify the fixed ID mapping."""
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"Cannot load tokenizer from {path}: {exc}") from exc
        if (not isinstance(payload, dict) or type(payload.get("version")) is not int
                or payload["version"] != 1 or payload.get("id_to_token") != list(VOCABULARY)):
            raise ValueError(f"Tokenizer at {path} must use version 1 and the fixed 32-token mapping")
        return cls()
