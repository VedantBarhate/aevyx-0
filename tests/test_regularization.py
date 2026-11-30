import pytest
import torch

from aevyx.model import AevyxModel
from training.regularization import range_penalty


def test_relative_penalty_and_gradients():
    x = torch.tensor([-4., 0., 2.], requires_grad=True)
    y = torch.tensor([10., -20.], requires_grad=True)
    penalty = range_penalty({"a": x, "b": y}, {"a": 2, "b": 10})
    assert float(penalty.detach()) == pytest.approx((1/3 + 1/2) / 2)
    penalty.backward()
    torch.testing.assert_close(x.grad, torch.tensor([-1/6, 0., 0.]))
    assert float(range_penalty({"a": torch.tensor([-2., 2.])}, {"a": 2})) == 0


def test_inference_has_no_penalty(monkeypatch):
    def fail(*args):
        raise AssertionError("inference attempted a training penalty")
    monkeypatch.setattr("training.regularization.range_penalty", fail)
    model = AevyxModel()
    assert sum(p.numel() for p in model.parameters()) == 1240
    assert model(torch.tensor([[1, 2]])).shape == (1, 2, 32)
