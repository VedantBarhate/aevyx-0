from dataclasses import replace

import numpy as np
import pytest

from aevyx.crypto.config import load_profiles
from aevyx.crypto.diagnostics import errors
from aevyx.crypto.serialization import Packet


@pytest.mark.parametrize("override", [
    {"degree": 512}, {"modulus": (60, 61, 60)}, {"modulus": (60, 40, 40, 40, 60)},
    {"scale_bits": 0}, {"scale_bits": float("inf")}, {"scale_bits": 30},
])
def test_bad_profiles(override):
    with pytest.raises(ValueError):
        replace(load_profiles()["basic"], **override)


def test_profile_budgets_and_serialization():
    profiles = load_profiles()
    assert [sum(p.modulus) for p in profiles.values()] == [200, 340, 400]
    packet = Packet("a", "basic", 2, b"native bytes")
    assert Packet.decode(packet.encode()) == packet
    with pytest.raises(ValueError, match="session"):
        packet.check("b", "basic", 2)
    with pytest.raises(ValueError, match="logical"):
        packet.check("a", "basic", 1)
    with pytest.raises(ValueError):
        Packet.decode(packet.encode()[:8])


def test_error_metrics_near_zero_and_nonfinite():
    summary = errors(np.array([1e-6, 3., np.nan, np.inf]), np.array([0., 1., 0., 2.]))
    assert summary["count"] == 4 and summary["nonfinite"] == 2
    assert summary["max"] == 2
    assert summary["mean"] == pytest.approx(1.0000005)
    assert summary["mean_relative"] == 1.5
    assert summary["rmse"] == pytest.approx(np.sqrt((4+1e-12)/2))
