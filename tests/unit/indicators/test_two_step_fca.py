"""Unit and regression tests for the vectorized 2SFCA / enhanced 2SFCA (S5)."""

from pathlib import Path

import numpy as np
import pytest

from engine.indicators.two_step_fca import (
    E2SFCAParams,
    cost_matrix,
    enhanced_two_step_fca,
    two_step_fca,
    weighted_capacity,
)

D0 = 1000.0
# 4 demand points (rows) x 3 facilities (columns), metres (ported from the legacy hand-computed case).
DISTANCES = np.array(
    [
        [100.0, 900.0, 2000.0],
        [500.0, 1500.0, 300.0],
        [2000.0, 800.0, 700.0],
        [1200.0, 1100.0, 1300.0],
    ]
)
POPULATION = np.array([100.0, 200.0, 300.0, 400.0])
CAPACITY = np.array([10.0, 20.0, 30.0])
EXPECTED_RATIOS = np.array([10 / 300, 20 / 400, 30 / 500])
EXPECTED_ACCESS = np.array(
    [10 / 300 + 20 / 400, 10 / 300 + 30 / 500, 20 / 400 + 30 / 500, 0.0]
)
FIXTURE = Path(__file__).parents[2] / "fixtures" / "access" / "legacy_50x10.npz"


def test_cost_matrix_is_euclidean_distance() -> None:
    demand = np.array([[0.0, 0.0], [3.0, 4.0]])
    supply = np.array([[0.0, 0.0], [6.0, 8.0], [3.0, 0.0]])

    result = cost_matrix(demand, supply)

    assert result.shape == (2, 3)
    assert result[0, 1] == pytest.approx(10.0)
    assert result[1, 0] == pytest.approx(5.0)
    assert result[1, 2] == pytest.approx(4.0)


def test_standard_2sfca_matches_hand_computed_values() -> None:
    ratios, access = two_step_fca(POPULATION, CAPACITY, DISTANCES, D0)

    assert ratios == pytest.approx(EXPECTED_RATIOS)
    assert access == pytest.approx(EXPECTED_ACCESS)


def test_catchment_boundary_is_inclusive() -> None:
    ratios, _ = two_step_fca(np.array([10.0]), np.array([5.0]), np.array([[1000.0]]), 1000.0)

    assert ratios[0] == pytest.approx(0.5)


def test_empty_catchment_gives_zero_ratio() -> None:
    cost = np.array([[5000.0, 10.0], [6000.0, 20.0]])

    ratios, access = two_step_fca(np.array([10.0, 10.0]), np.array([7.0, 8.0]), cost, 100.0)
    ratios_e, _ = enhanced_two_step_fca(
        np.array([10.0, 10.0]), np.array([7.0, 8.0]), cost, E2SFCAParams(d0_m=100.0, k=2)
    )

    assert ratios[0] == 0.0
    assert ratios_e[0] == 0.0
    assert access.shape == (2,)


def test_zero_population_catchment_gives_zero_ratio_not_nan() -> None:
    ratios, access = two_step_fca(np.array([0.0]), np.array([5.0]), np.array([[10.0]]), 100.0)

    assert ratios[0] == 0.0
    assert access[0] == 0.0


def test_enhanced_without_decay_or_weights_equals_standard() -> None:
    params = E2SFCAParams(
        d0_m=D0,
        beta_m=1e12,
        k=len(CAPACITY),
        class_bonus_weight=0.0,
        ownership_factor={},
    )

    ratios, access = enhanced_two_step_fca(POPULATION, CAPACITY, DISTANCES, params)

    assert ratios == pytest.approx(EXPECTED_RATIOS)
    assert access == pytest.approx(EXPECTED_ACCESS)


def test_enhanced_k_larger_than_supply_works() -> None:
    params = E2SFCAParams(d0_m=D0, beta_m=1e12, k=50)

    _, access = enhanced_two_step_fca(POPULATION, CAPACITY, DISTANCES, params)

    assert access.shape == (4,)
    assert np.all(np.isfinite(access))


def test_enhanced_k_limits_to_nearest_facilities() -> None:
    params = E2SFCAParams(d0_m=D0, beta_m=1e12, k=1)

    ratios, access = enhanced_two_step_fca(POPULATION, CAPACITY, DISTANCES, params)

    # Nearest facility per demand point: h0, h2, h2, h0 (the last is out of the catchment).
    expected = np.array([ratios[0], ratios[2], ratios[2], 0.0])
    assert access == pytest.approx(expected)


def test_enhanced_k_ties_broken_by_facility_index() -> None:
    cost = np.array([[100.0, 100.0, 100.0]])
    params = E2SFCAParams(d0_m=1000.0, beta_m=1e12, k=1)

    ratios, access = enhanced_two_step_fca(np.array([10.0]), np.array([1.0, 2.0, 4.0]), cost, params)

    assert access[0] == pytest.approx(ratios[0])


def test_enhanced_decay_weights_ratio_and_score() -> None:
    cost = np.array([[1800.0]])
    params = E2SFCAParams(d0_m=3600.0, beta_m=1800.0, k=1)
    w = np.exp(-0.5)

    ratios, access = enhanced_two_step_fca(np.array([100.0]), np.array([10.0]), cost, params)

    assert ratios[0] == pytest.approx(10.0 / (100.0 * w))
    assert access[0] == pytest.approx(10.0 / (100.0 * w) * w)


def test_gaussian_decay_is_one_at_origin_and_e_minus_half_at_beta() -> None:
    params = E2SFCAParams(d0_m=1e9, beta_m=1800.0, k=1)
    pop, cap = np.array([1.0]), np.array([1.0])

    r0, _ = enhanced_two_step_fca(pop, cap, np.array([[0.0]]), params)
    rb, _ = enhanced_two_step_fca(pop, cap, np.array([[1800.0]]), params)

    assert r0[0] == pytest.approx(1.0)
    assert rb[0] == pytest.approx(1.0 / np.exp(-0.5))


def test_weighted_capacity_public_over_private() -> None:
    params = E2SFCAParams()

    result = weighted_capacity(
        np.array([300.0, 300.0, 300.0]),
        ["public", "private", "mutual"],
        ["Hospitales Generales"] * 3,
        params,
    )

    assert result[0] / result[1] == pytest.approx(1.2)
    assert result[2] == pytest.approx(result[1])


def test_weighted_capacity_class_bonuses_and_default() -> None:
    params = E2SFCAParams()

    result = weighted_capacity(
        np.array([100.0, 100.0, 100.0]),
        ["private"] * 3,
        [
            "Hospitales Generales",
            "Hospitales de salud mental y tratamiento de toxicomanías",
            "Hospitales Geriátricos",
        ],
        params,
    )

    assert result == pytest.approx([100 + 0.3 * 50, 100 + 0.3 * 20, 100 + 0.3 * 30])


def test_weighted_capacity_unknown_ownership_uses_factor_one() -> None:
    params = E2SFCAParams()

    result = weighted_capacity(np.array([100.0]), ["default"], ["Hospitales Generales"], params)

    assert result[0] == pytest.approx(115.0)


def test_weighted_capacity_uses_custom_weights() -> None:
    params = E2SFCAParams(bed_weight=2.0, class_bonus_weight=1.0)

    result = weighted_capacity(np.array([10.0]), ["public"], ["Hospitales Generales"], params)

    assert result[0] == pytest.approx(1.2 * (20.0 + 50.0))


def test_scores_are_non_negative_and_deterministic() -> None:
    rng = np.random.default_rng(7)
    cost = rng.uniform(0, 6000, size=(30, 6))
    pop = rng.integers(0, 300, size=30).astype(float)
    cap = rng.uniform(10, 500, size=6)
    params = E2SFCAParams()

    first = enhanced_two_step_fca(pop, cap, cost, params)
    second = enhanced_two_step_fca(pop, cap, cost, params)
    std = two_step_fca(pop, cap, cost, 3600.0)

    for a, b in zip(first, second, strict=True):
        assert np.array_equal(a, b)
    assert all(np.all(arr >= 0) for arr in (*first, *std))


@pytest.fixture(scope="module")
def legacy():
    return np.load(FIXTURE)


def test_matches_legacy_standard_2sfca(legacy) -> None:
    cost = cost_matrix(legacy["demand_xy"], legacy["supply_xy"])

    ratios, access = two_step_fca(legacy["population"], legacy["beds"], cost, 3600.0)

    assert cost == pytest.approx(legacy["cost"], rel=1e-9)
    assert ratios == pytest.approx(legacy["std_ratio"], rel=1e-9)
    assert access == pytest.approx(legacy["std_access"], rel=1e-9)


def test_matches_legacy_enhanced_2sfca(legacy) -> None:
    params = E2SFCAParams()
    capacity = weighted_capacity(
        legacy["beds"], list(legacy["ownership"]), list(legacy["hospital_class"]), params
    )

    ratios, access = enhanced_two_step_fca(legacy["population"], capacity, legacy["cost"], params)

    assert capacity == pytest.approx(legacy["enh_capacity"], rel=1e-9)
    assert ratios == pytest.approx(legacy["enh_ratio"], rel=1e-9)
    assert access == pytest.approx(legacy["enh_access"], rel=1e-9)
