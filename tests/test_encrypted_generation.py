"""Fast token/state, failure and sequence checks with a controlled predictor."""

import os
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pytest

from aevyx.crypto.generation import distance, generate, selector, trajectory
from aevyx.crypto.generation_state import GenerationState


def test_state_preserves_whitespace_history_positions_and_eos():
    state = GenerationState.start("  the    quick   brown  ", 4)
    assert state.prompt == "the quick brown"
    assert len(state.context) == 16 and state.context[0] == 30
    assert state.append(26) == " "
    assert state.append(26) == " "
    assert state.append(29) == "?"
    assert state.context[-3:] == [26, 26, 29] and 30 not in state.context
    weights = dict(tokens=np.zeros((32, 8)), positions=np.arange(16)[:, None])
    assert state.embed(weights)[:, 0].tolist() == list(range(16))
    assert state.append(31) == ""
    assert state.continuation == "  ?" and state.stop_reason == "eos"
    assert state.generated == [26, 26, 29, 31]
    with pytest.raises(ValueError):
        state.append(0)


def test_empty_long_and_budgets():
    assert GenerationState.start("", 1).context == [30]
    assert GenerationState.start("a" * 40, 1).context == [0] * 16
    with pytest.raises(ValueError):
        GenerationState.start("", 0)
    with pytest.raises(ValueError):
        GenerationState.start("1", 3)
    with pytest.raises(ValueError):
        GenerationState.start("", 1).append(30)
    long = GenerationState.start("a" * 40, 17)
    for _ in range(17):
        long.append(1)
    assert long.context == [1] * 16
    assert long.generated == [1] * 17 and long.continuation == "b" * 17
    assert long.stop_reason == "max_tokens"


def test_decoder_validation_and_tie():
    logits = np.zeros(32)
    logits[30] = 999
    assert selector()(logits) == 0
    logits[31] = 1
    assert selector()(logits) == 31
    with pytest.raises(ValueError):
        selector()(np.ones(31))
    with pytest.raises(ValueError):
        selector()(np.full(32, np.nan))
    a = selector("sample", 0.8, 5, 0.9, 42)
    b = selector("sample", 0.8, 5, 0.9, 42)
    assert [a(logits) for _ in range(10)] == [b(logits) for _ in range(10)]


class Client:
    def encrypt(self, carrier, *, timing):
        assert (
            len(carrier) == 32
            and carrier[8] == 1
            and np.count_nonzero(carrier[9:]) == 0
        )
        timing.update(encrypt=0, serialize=0)
        return SimpleNamespace(data=uuid4().bytes)

    def decrypt(self, packet, *, timing):
        return packet.logits


class Worker:
    def __init__(self, responses):
        self.responses = iter(responses)

    def forward_last_encrypted(self, packets):
        token = next(self.responses)
        if isinstance(token, BaseException):
            raise token
        values = np.zeros(32)
        values[token] = 1
        return SimpleNamespace(length=32, logits=values, data=b"x"), [
            dict(operation="load", chain_index=8),
            dict(operation="bias", chain_index=0),
        ]


@pytest.mark.parametrize(
    "problem,stop",
    [
        (TimeoutError(), "timeout"),
        (EOFError(), "evaluator_failure"),
        (KeyboardInterrupt(), "cancelled"),
        (MemoryError(), "resource_limit"),
        (ValueError(), "protocol_error"),
    ],
)
def test_interrupted_generation_keeps_partial_text(problem, stop):
    weights = dict(tokens=np.zeros((32, 8)), positions=np.zeros((16, 8)))
    result = generate(
        GenerationState.start("", 3),
        weights,
        Client(),
        Worker([0, problem]),
        choose=selector(),
    )
    assert result["continuation"] == "a"
    assert (
        result["stop_reason"] == stop
        and result["failures"] == 1
        and result["attempts"] == 2
    )
    assert not result["complete"]


def test_mock_eos_and_trajectory():
    weights = dict(tokens=np.zeros((32, 8)), positions=np.zeros((16, 8)))
    local = GenerationState.start("", 4)
    updates = []
    result = generate(
        local,
        weights,
        Client(),
        Worker([0, 26, 31]),
        choose=selector(),
        progress=lambda done, budget, context, elapsed: updates.append(
            (done, budget, context, elapsed)
        ),
    )
    assert [update[:3] for update in updates] == [(0, 4, 1), (1, 4, 2), (2, 4, 3)]
    assert sorted(update[3] for update in updates) == [update[3] for update in updates]
    assert [row["context"] for row in result["steps"]] == [1, 2, 3]
    assert (
        result["continuation"] == "a "
        and result["tokens"] == 3
        and result["stop_reason"] == "eos"
    )
    expected = GenerationState.start("", 4)
    for token in (0, 1, 31):
        expected.append(token)
    comparison = trajectory(local, expected)
    assert comparison["first_divergence"] == 2 and comparison["common_prefix"] == 1
    assert comparison["token_distance"] == comparison["text_distance"] == 1
    assert comparison["eos_agreement"] and distance("", "foo") == 3


@pytest.mark.crypto
@pytest.mark.generation_native
def test_native_encrypted_generation():
    if os.environ.get("AEVYX_NATIVE_GENERATION") != "1":
        pytest.skip(
            "Set AEVYX_NATIVE_GENERATION=1 for a real two-step native generation test"
        )
    from experiments.crypto.stage6 import execute

    (result,) = execute([dict(id="test", prompt="", budget=2)])
    assert result["trajectory"]["exact"] and result["successes"] == 2
    assert result["session_closed"] and not result["setup"]["has_secret"]
    assert result["initializations"] == result["public_transmissions"] == 1
    assert [row["context"] for row in result["steps"]] == [1, 2]
    assert len({row["ipc"]["request"] for row in result["steps"]}) == 2
    for step in result["steps"]:
        assert set(step["start_indices"]) == {8} and step["end_index"] == 0
        assert step["fresh_distinct"] and step["verification"]["errors"]["max"] < 0.01
