import math

import pytest
import torch
from torch.utils.data import DataLoader, TensorDataset

from aevyx.checkpoint import load_checkpoint
from aevyx.config import load_config
from aevyx.model import AevyxModel
from training.evaluate import evaluate
from training.metrics import TokenMetrics, cross_entropy
from training.train import make_optimizer, train, train_epoch


def test_token_weighted_metrics():
    metrics = TokenMetrics()
    metrics.update(1., torch.tensor([[0., 1.]]), torch.tensor([1]))
    metrics.update(3., torch.tensor([[0., 1.]] * 3), torch.tensor([0, 0, 1]))
    result = metrics.result()
    assert result["loss"] == 2.5
    assert result["accuracy"] == .5
    assert result["tokens"] == 4
    assert result["perplexity"] == pytest.approx(math.exp(2.5))
    assert result["bits_per_character"] == pytest.approx(2.5 / math.log(2))
    assert float(cross_entropy(torch.zeros(1, 4, 32), torch.zeros(1, 4, dtype=torch.long))) == pytest.approx(
        math.log(32)
    )
    overflow = TokenMetrics(loss_sum=1000., tokens=1).result()
    assert overflow["perplexity"] is None and overflow["perplexity_overflow"]


def controlled_dataset():
    pattern = torch.tensor([30, 2, 0, 19, 27, 31] * 4)
    windows = torch.stack([pattern[start:start + 17] for start in range(6)])
    return TensorDataset(windows[:, :-1], windows[:, 1:])


def test_controlled_overfit():
    settings = load_config()["training"]
    torch.set_num_threads(settings["cpu_threads"])
    model = AevyxModel()
    batches = DataLoader(controlled_dataset(), batch_size=6)
    optimizer = make_optimizer(model, settings)
    original = [parameter.detach().clone() for parameter in model.parameters()]
    initial = evaluate(model, batches)
    for _ in range(200):
        train_epoch(model, batches, optimizer, settings["gradient_clip_norm"])
    final = evaluate(model, batches)
    print(f"Controlled overfit, 6 windows, 200 steps: {initial['loss']:.9f} -> "
          f"{final['loss']:.9f}, accuracy {final['accuracy']:.6f}")
    assert final["loss"] < .2 * initial["loss"]
    assert final["accuracy"] > .95
    assert all(not torch.equal(before, after) for before, after in zip(original, model.parameters()))
    assert all(parameter.grad.isfinite().all() for parameter in model.parameters())


def test_nonfinite_loss_stops_before_update():
    model = AevyxModel()
    optimizer = make_optimizer(model, load_config()["training"])
    with torch.no_grad():
        model.head.bias.fill_(float("nan"))
    original = model.head.weight.detach().clone()
    with pytest.raises(FloatingPointError, match="Non-finite cross-entropy"):
        train_epoch(model, DataLoader(controlled_dataset(), batch_size=6), optimizer, 1.)
    assert torch.equal(model.head.weight, original)
    assert not optimizer.state


def test_nonfinite_gradient_stops_before_update():
    model = AevyxModel()
    optimizer = make_optimizer(model, load_config()["training"])
    hook = model.head.weight.register_hook(lambda gradient: torch.full_like(gradient, float("inf")))
    original = model.head.weight.detach().clone()
    try:
        with pytest.raises(FloatingPointError, match="Non-finite gradient norm"):
            train_epoch(model, DataLoader(controlled_dataset(), batch_size=6), optimizer, 1.)
    finally:
        hook.remove()
    assert torch.equal(model.head.weight, original)
    assert not optimizer.state


def test_deterministic_training_and_resume(tmp_path):
    config = load_config()
    config["training"].update(epochs=2, batch_size=4, cpu_threads=1)
    dataset = controlled_dataset()

    def run(name, *, resume=False):
        folder = tmp_path / name
        history = train(config, dataset, dataset, run_dir=folder, checkpoint_dir=folder,
                        dataset_hashes={"train": "controlled"}, resume=resume)
        model, state = load_checkpoint(folder / "aevyx0_last.pt", config["model"])
        return history, model, state

    full, model, state = run("full")
    repeat, repeated, _ = run("repeat")
    config["training"]["epochs"] = 1
    run("resume")
    config["training"]["epochs"] = 2
    resumed, restored, resumed_state = run("resume", resume=True)
    for candidate in (repeated, restored):
        assert all(torch.equal(a, b) for a, b in zip(model.parameters(), candidate.parameters()))
    for candidate in (repeat, resumed):
        assert candidate["optimizer_steps"] == full["optimizer_steps"] == 4
        assert candidate["windows_processed"] == 12
        assert [row["training"]["loss"] for row in candidate["epochs"]] == [
            row["training"]["loss"] for row in full["epochs"]
        ]
    assert resumed_state["epoch"] == 2
    assert torch.equal(state["shuffle_rng"], resumed_state["shuffle_rng"])
    for key, parameter_state in state["optimizer"]["state"].items():
        for name, tensor in parameter_state.items():
            assert torch.equal(tensor, resumed_state["optimizer"]["state"][key][name])
