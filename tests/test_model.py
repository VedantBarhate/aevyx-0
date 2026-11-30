import pytest
import torch

from aevyx.model import AevyxModel


def test_parameter_count_initialization_shapes_and_gradients():
    model = AevyxModel()
    assert [p.numel() for p in model.parameters()] == [
        256, 128, 64, 8, 64, 8, 64, 8, 64, 8, 128, 16, 128, 8, 256, 32,
    ]
    assert sum(p.numel() for p in model.parameters() if p.requires_grad) == 1240
    assert all(torch.equal(a, b) for a, b in zip(model.parameters(), AevyxModel().parameters()))
    assert not torch.equal(model.token_embeddings.weight, AevyxModel(seed=43).token_embeddings.weight)
    ids = torch.arange(16).repeat(32, 1)
    embeddings = model.embed(ids)
    assert embeddings.shape == (32, 16, 8)
    logits = model(ids)
    assert logits.shape == (32, 16, 32)
    torch.testing.assert_close(logits, model.forward_embeddings(embeddings))
    assert logits.isfinite().all()
    logits.square().mean().backward()
    assert all(p.grad is not None and p.grad.isfinite().all() for p in model.parameters())


@pytest.mark.parametrize("batch", [1, 4])
@torch.inference_mode()
def test_last_query_every_length(batch):
    model = AevyxModel(seed=9)
    ids = torch.randint(32, (batch, 16), generator=torch.Generator().manual_seed(8))
    calls = []
    with torch.no_grad():
        hook = model.block.attention.query.register_forward_pre_hook(
            lambda _, args: calls.append(args[0].shape[1])
        )
        try:
            for length in range(1, 17):
                embeddings = model.embed(ids[:, :length])
                full = model.forward_embeddings(embeddings)[:, -1]
                last = model.forward_last_embeddings(embeddings)
                assert last.shape == (batch, 32)
                assert calls[-2:] == [length, 1]
                torch.testing.assert_close(last, full, atol=1e-5, rtol=1e-5)
        finally:
            hook.remove()


def test_full_model_causality():
    model = AevyxModel()
    ids = torch.tensor([[1, 2, 3, 4, 5], [1, 2, 3, 24, 25]])
    logits = model(ids)
    torch.testing.assert_close(logits[0, :3], logits[1, :3], atol=1e-7, rtol=1e-6)
    assert not torch.allclose(logits[0, 3:], logits[1, 3:])
    torch.testing.assert_close(model(ids[:, :3]), logits[:, :3], atol=1e-7, rtol=1e-6)
