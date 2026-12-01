from itertools import combinations

import pytest

from experiments.crypto.packed_dominance import product, remap, rotation_steps, schedule
from experiments.crypto.selection_tournament import mux


@pytest.mark.parametrize("count", [4, 8, 31])
def test_favorable_factors_cover_every_opponent(count):
    pairs, factors = schedule(count)
    ids = [*range(30), 31] if count == 31 else list(range(count))
    assert pairs == list(combinations(ids, 2))
    assert len(factors) == count - 1
    for lane, candidate in enumerate(ids):
        incident = []
        for factor in factors:
            index, invert = factor[lane]
            a, b = pairs[index]
            assert candidate in (a, b)
            assert invert == (candidate == a)
            incident.append(b if candidate == a else a)
        assert sorted(incident) == [x for x in ids if x != candidate]
    if count == 31:
        assert len(pairs) == 465 and all(30 not in pair for pair in pairs)


class PlainOps:
    def EvalRotate(self, ct, shift):
        return ct[shift:] + ct[:shift]

    def MakeCKKSPackedPlaintext(self, mask):
        return mask

    def EvalMult(self, a, b):
        return [x * y for x, y in zip(a, b)]

    def EvalAdd(self, a, b):
        return [x + y for x, y in zip(a, b)]


def test_public_remap_selects_and_duplicates_slots():
    assert remap(PlainOps(), list(range(8)), [(6, 0, 1), (6, 1, -1), (1, 3, 1)]) == [
        6,
        -6,
        0,
        1,
        0,
        0,
        0,
        0,
    ]


def test_exact_boolean_dominance_resolves_lower_id_tie_and_rank_count():
    scores = [-2, 5, 5, 0.25]
    pairs, factors = schedule(4)
    bits = [int(scores[i] < scores[j]) for i, j in pairs]
    packed = [
        [(1 - bits[index] if invert else bits[index]) for index, invert in row]
        for row in factors
    ]
    ranks = [sum(column) for column in zip(*packed)]
    assert product(PlainOps(), packed) == [0, 1, 0, 0]
    assert ranks == [0, 3, 2, 1]


def test_rotation_plan_and_encrypted_identity_mux_wiring():
    pairs, factors = schedule(4)
    assert rotation_steps(pairs, factors, 4) == [1, 2, 3]

    class Ops(PlainOps):
        def EvalSub(self, a, b):
            return [x - y for x, y in zip(a, b)]

    assert mux(Ops(), [0, 1], [1, 2], [5, 7]) == [1, 7]


def test_resource_phase_marker_records_last_active_operation(tmp_path):
    from experiments.crypto.openfhe_recovery import mark

    mark(tmp_path, "packing")
    mark(tmp_path, "comparison")
    assert (tmp_path / "phase").read_text(encoding="utf-8") == "comparison"
