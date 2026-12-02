"""Largest-remainder apportionment (REFACTOR_SPEC #14, CHANGELOG #8).

Cases ported from the legacy ``tests/unit/test_dasymetric_population.py`` (S11) plus NaN weights
(stage 2 review, S10). The legacy model truncated each parcel's share with int(), so Carabaña
(2,169 inhabitants, 1,508 parcels) kept only 1,615.
"""

import math

import pytest

from engine.models._apportion import apportion


def test_distributes_exactly_the_total() -> None:
    assert sum(apportion([1.0] * 1508, 2169)) == 2169


def test_is_proportional_up_to_one_person() -> None:
    shares = apportion([5.0, 3.0, 2.0], 7)
    exact = [3.5, 2.1, 1.4]
    assert all(abs(s - e) < 1 for s, e in zip(shares, exact, strict=True))
    assert sum(shares) == 7


def test_gives_nothing_to_zero_weight() -> None:
    shares = apportion([0.0, 1.0, 1.0], 3)
    assert shares[0] == 0
    assert sum(shares) == 3


def test_all_zero_weights_spread_uniformly() -> None:
    shares = apportion([0.0, 0.0, 0.0, 0.0], 10)
    assert sum(shares) == 10
    assert max(shares) - min(shares) <= 1


def test_rejects_negative_inputs() -> None:
    with pytest.raises(ValueError):
        apportion([1.0, -1.0], 5)
    with pytest.raises(ValueError):
        apportion([1.0, 1.0], -5)


def test_rejects_nan_weights_instead_of_spreading_uniformly() -> None:
    """A NaN weight made the sum NaN and silently fell into the uniform fallback ([4, 3, 3])."""
    with pytest.raises(ValueError, match="NaN"):
        apportion([1.0, math.nan, 2.0], 10)
