import pytest

from experiments.crypto.stage08 import execute, trajectory


def predictors(tokens):
    queue = iter(tokens)

    def predict(_):
        scores = [-50] * 32
        scores[30] = 100
        scores[next(queue)] = -1
        return scores

    return predict


@pytest.mark.parametrize(
    "requested,ids,active,visible,finished",
    [
        ([31, 7, 8], [31, 31, 31], [True, False, False], [False, False, False], True),
        ([7, 31, 8], [7, 31, 31], [True, True, False], [True, False, False], True),
        ([7, 8, 9], [7, 8, 9], [True, True, True], [True, True, True], False),
    ],
)
def test_fixed_schedule_masking(requested, ids, active, visible, finished):
    result = trajectory([30], 3, predictors(requested))
    assert [x["token"] for x in result["slots"]] == ids
    assert [x["active"] for x in result["slots"]] == active
    assert [x["visible"] for x in result["slots"]] == visible
    assert result["finished"] is finished


def test_token_only_context_slides_without_mutating_input():
    starting = list(range(15))
    recorded = []
    predict = predictors([7, 8, 9])

    def capture(context):
        recorded.append(context.copy())
        return predict(context)

    trajectory(starting, 3, capture)
    assert starting == list(range(15))
    assert recorded == [starting, [*starting, 7], [*starting[1:], 7, 8]]


def test_lower_id_wins_tie_and_bos_never_wins():
    scores = [-50] * 32
    scores[30] = 100
    scores[7] = scores[31] = 10
    assert trajectory([30], 1, lambda _: scores)["slots"][0]["token"] == 7


@pytest.mark.parametrize(
    "context,budget", [([], 1), (list(range(17)), 1), ([30], 0), ([30], 4)]
)
def test_invalid_generation_dimensions(context, budget):
    with pytest.raises(ValueError, match="public budget"):
        trajectory(context, budget, lambda _: None)


@pytest.mark.parametrize("timeout,approved", [(10800, False), (10801, True), (0, True)])
def test_private_run_requires_bounded_approval(timeout, approved):
    with pytest.raises(PermissionError, match="explicit approval"):
        execute({}, timeout, approved)
