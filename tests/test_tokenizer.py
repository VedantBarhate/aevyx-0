import json
import string

import pytest

from aevyx.tokenizer import CharacterTokenizer


def test_fixed_mapping_and_normalization():
    tokenizer = CharacterTokenizer()
    characters = string.ascii_lowercase + " .,?"
    assert tokenizer.vocab_size == 32
    assert tokenizer.encode(characters, True, True) == [30, *range(30), 31]
    assert len(set(tokenizer.decode([token], False) for token in range(32))) == 32
    encoded = tokenizer.encode("  THE\tSky\n is  BLUE.  ", True, True)
    assert tokenizer.decode(encoded) == "the sky is blue."
    assert tokenizer.decode(encoded, False) == "<BOS>the sky is blue.<EOS>"
    assert tokenizer.encode("") == []
    assert tokenizer.encode("", True, True) == [30, 31]


@pytest.mark.parametrize("value", ["hello!", "caf\u00e9", "a\u00a0b", "<BOS>", "123"])
def test_unsupported_text(value):
    with pytest.raises(ValueError, match="Unsupported character"):
        CharacterTokenizer().encode(value)


@pytest.mark.parametrize("value", [-1, 32, True, 3.0, "1"])
def test_invalid_ids(value):
    with pytest.raises(ValueError, match="Invalid token ID"):
        CharacterTokenizer().decode([value])


def test_serialization(tmp_path):
    path = tmp_path / "tokenizer.json"
    tokenizer = CharacterTokenizer()
    tokenizer.save(path)
    loaded = CharacterTokenizer.load(path)
    for token in range(32):
        assert loaded.decode([token], False) == tokenizer.decode([token], False)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["id_to_token"].reverse()
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="fixed 32-token mapping"):
        CharacterTokenizer.load(path)
