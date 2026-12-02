import pytest

from experiments.crypto.stage76 import MIB, budget, guard_reason, winner


def test_extended_timeout_requires_approval():
    budget(1, 600, False)
    with pytest.raises(PermissionError):
        budget(1, 601, False)
    budget(1, 7200, True)
    budget(16, 28800, True)
    with pytest.raises(ValueError):
        budget(1, 7201, True)
    with pytest.raises(ValueError):
        budget(16, 28801, True)


@pytest.mark.parametrize(
    "field,value,expected",
    [
        ("elapsed", 601, "approved timeout"),
        ("rss", 8192 * MIB, "8 GiB process tree limit"),
        ("guest", 511 * MIB, "guest memory reserve"),
        ("host", 383 * MIB, "host memory reserve"),
        ("scratch", 8193 * MIB, "scratch disk guard"),
        ("free_disk", 511 * MIB, "scratch disk guard"),
    ],
)
def test_integrated_guard(field, value, expected):
    args = dict(
        elapsed=1,
        timeout=600,
        rss=1,
        guest=1024 * MIB,
        host=1024 * MIB,
        scratch=1,
        free_disk=1024 * MIB,
    )
    assert guard_reason(**args) is None
    args[field] = value
    assert guard_reason(**args) == expected


def test_stage76_selection_reference():
    scores = [-20] * 32
    scores[30] = 100
    scores[31] = -10
    assert winner(scores) == 31
    scores[2] = -10
    assert winner(scores) == 2
