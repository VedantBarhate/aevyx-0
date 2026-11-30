import pytest
import torch

from aevyx.checkpoint import load_checkpoint, save_checkpoint
from aevyx.config import load_config
from aevyx.model import AevyxModel
from training.train import make_optimizer


def test_checkpoint_and_compatibility(tmp_path):
    config = load_config()
    model = AevyxModel()
    optimizer = make_optimizer(model, config["training"])
    ids = torch.tensor([[0, 1, 2], [3, 4, 5]])
    model(ids).sum().backward()
    optimizer.step()
    path = tmp_path / "model.pt"
    save_checkpoint(path, model, optimizer, {"epoch": 1, "global_step": 1})
    restored, payload = load_checkpoint(path, config["model"])
    torch.testing.assert_close(restored(ids), model(ids), rtol=0, atol=0)
    for length in range(1, model.context_length + 1):
        inputs = ids.repeat(1, 6)[:, :length]
        embeddings = restored.embed(inputs)
        torch.testing.assert_close(restored.forward_last_embeddings(embeddings),
                                   restored.forward_embeddings(embeddings)[:, -1], rtol=1e-5, atol=1e-5)
    assert payload["epoch"] == payload["global_step"] == 1
    assert payload["optimizer"]["state"]
    with pytest.raises(ValueError, match="architecture"):
        load_checkpoint(path, config["model"] | {"activation_coefficient": .2})
    payload["tokenizer_sha256"] = "wrong"
    torch.save(payload, path)
    with pytest.raises(ValueError, match="tokenizer"):
        load_checkpoint(path, config["model"])


def test_legacy_format_is_rejected(tmp_path):
    path = tmp_path / "legacy.pt"
    torch.save({"format_version": 1}, path, _use_new_zipfile_serialization=False)
    with pytest.raises(ValueError, match="ZIP format"):
        load_checkpoint(path, load_config()["model"])
