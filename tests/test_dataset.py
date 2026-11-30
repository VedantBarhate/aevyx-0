import pytest
import torch
from torch.utils.data import DataLoader

from aevyx.tokenizer import CharacterTokenizer
from training.dataset import NextCharacterDataset


def test_windows_and_dataloader(tmp_path):
    sentences = ["the sky is blue.", "the girl reads a book.", "the cat drinks milk."]
    tokenizer = CharacterTokenizer()
    path = tmp_path / "train.txt"
    path.write_text("\n".join(sentences), encoding="utf-8")
    dataset = NextCharacterDataset.from_file(path, tokenizer, context_length=16, stride=3)
    stream = [token for sentence in sentences for token in tokenizer.encode(sentence, True, True)]
    assert len(dataset) == len(range(0, len(stream) - 16, 3))
    for position in range(len(dataset)):
        inputs, targets = dataset[position]
        assert inputs.shape == targets.shape == (16,)
        assert inputs.dtype == targets.dtype == torch.long
        assert inputs.device.type == targets.device.type == "cpu"
        assert inputs.tolist() == stream[3 * position:3 * position + 16]
        assert targets.tolist() == stream[3 * position + 1:3 * position + 17]
        assert bool(((inputs >= 0) & (inputs <= 31)).all())
        assert bool(((targets >= 0) & (targets <= 31)).all())
    assert torch.equal(dataset[-1][0], dataset[len(dataset) - 1][0])
    for invalid in (len(dataset), -len(dataset) - 1):
        with pytest.raises(IndexError, match="out of range"):
            dataset[invalid]
    inputs, targets = next(iter(DataLoader(dataset, batch_size=4)))
    assert inputs.shape == targets.shape == (4, 16)
    assert torch.equal(inputs[:, 1:], targets[:, :-1])


@pytest.mark.parametrize(("sentences", "context", "stride", "error"), [
    ([], 16, 1, "Need at least 17 tokens"),
    (["hi."], 16, 1, "Need at least 17 tokens"),
    ([" "], 16, 1, "Empty sentence on line 1"),
    (["hi!"], 16, 1, "Invalid sentence on line 1"),
    (["hi."], 0, 1, "context_length"),
    (["hi."], 16, 0, "stride"),
])
def test_invalid_dataset(sentences, context, stride, error):
    with pytest.raises(ValueError, match=error):
        NextCharacterDataset(sentences, CharacterTokenizer(), context, stride)
