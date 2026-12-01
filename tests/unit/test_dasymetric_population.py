"""Population conservation in the parcel-based dasymetric model.

REFACTOR_SPEC guarantee #14. The legacy model truncated each parcel's share
with int(), so Carabaña (2,169 inhabitants, 1,508 parcels) kept only 1,615.
"""

from types import SimpleNamespace

import pytest
from data_processing.models.dasymetric.apportionment import apportion
from data_processing.models.dasymetric.parcel_based_dasymetric import (
    ParcelBasedDasymetricConfig,
    ParcelBasedDasymetricModel,
)


def test_apportion_distributes_exactly_the_total() -> None:
    weights = [1.0] * 1508

    shares = apportion(weights, 2169)

    assert sum(shares) == 2169


def test_apportion_is_proportional_up_to_one_person() -> None:
    weights = [5.0, 3.0, 2.0]

    shares = apportion(weights, 7)

    exact = [3.5, 2.1, 1.4]
    assert all(abs(s - e) < 1 for s, e in zip(shares, exact, strict=True))
    assert sum(shares) == 7


def test_apportion_gives_nothing_to_zero_weight() -> None:
    shares = apportion([0.0, 1.0, 1.0], 3)

    assert shares[0] == 0
    assert sum(shares) == 3


def test_apportion_with_all_zero_weights_spreads_uniformly() -> None:
    shares = apportion([0.0, 0.0, 0.0, 0.0], 10)

    assert sum(shares) == 10
    assert max(shares) - min(shares) <= 1


def test_apportion_rejects_negative_inputs() -> None:
    with pytest.raises(ValueError):
        apportion([1.0, -1.0], 5)
    with pytest.raises(ValueError):
        apportion([1.0, 1.0], -5)


def make_parcel(weight: float, area_m2: float) -> SimpleNamespace:
    return SimpleNamespace(
        generation_parameters={"population_weight": weight, "parcel_area_m2": area_m2},
        area=area_m2 / 1e6,
        population=0,
        population_density=0.0,
    )


def test_dasymetric_model_conserves_census_population() -> None:
    """Regression: Carabaña-like case, many small parcels with < 2 inhabitants each."""
    model = ParcelBasedDasymetricModel(ParcelBasedDasymetricConfig(expected_population=2169))
    parcels = [make_parcel(10.0, 300.0 + (i % 7) * 50) for i in range(1508)]

    model._distribute_population_across_strategies(parcels)

    assert sum(p.population for p in parcels) == 2169
