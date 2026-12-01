"""Unit tests for surface normalization and comparison metrics.

REFACTOR_SPEC guarantees #8-#10. Thesis §4.3.5, phases 3-4: every surface is
min-max normalized to [0, 1], the proximity ground truth is inverted as
F* = 1 - F'_ground_truth, and surfaces are compared with MAE, RMSE and SSIM.
"""

import numpy as np
import pytest
from indicator_engine.evaluation.metrics_calculator import MetricsCalculator
from indicator_engine.evaluation.surface_normalizer import (
    SurfaceNormalizer,
    proximity_to_accessibility,
)

GRID = 40


def gradient_surface(low: float, high: float) -> np.ndarray:
    """Smooth 2D surface with spatial structure, values in [low, high]."""
    x, y = np.meshgrid(np.linspace(0, 1, GRID), np.linspace(0, 1, GRID))
    unit = (np.sin(3 * x) + np.cos(2 * y) + 2) / 4
    unit = (unit - unit.min()) / (unit.max() - unit.min())
    return low + unit * (high - low)


@pytest.fixture
def normalizer() -> SurfaceNormalizer:
    return SurfaceNormalizer()


@pytest.fixture
def calculator() -> MetricsCalculator:
    return MetricsCalculator()


# --- #8 min-max normalization -------------------------------------------------


def test_minmax_maps_surface_onto_unit_interval(normalizer: SurfaceNormalizer) -> None:
    surface = gradient_surface(120.0, 850.0)

    result = normalizer.normalize_surface(surface, method="minmax")

    assert result.normalized_surface.min() == pytest.approx(0.0)
    assert result.normalized_surface.max() == pytest.approx(1.0)


def test_minmax_of_constant_surface_has_no_nan(normalizer: SurfaceNormalizer) -> None:
    surface = np.full((GRID, GRID), 7.0)

    result = normalizer.normalize_surface(surface, method="minmax")

    assert np.all(np.isfinite(result.normalized_surface))


# --- objective surface: F* = 1 - minmax(proximity) ----------------------------


def test_accessibility_from_proximity_in_metres_lies_in_unit_interval() -> None:
    proximity_metres = gradient_surface(120.0, 850.0)

    accessibility = proximity_to_accessibility(proximity_metres)

    assert accessibility.min() == pytest.approx(0.0)
    assert accessibility.max() == pytest.approx(1.0)


def test_accessibility_is_highest_where_services_are_closest() -> None:
    proximity_metres = gradient_surface(120.0, 850.0)

    accessibility = proximity_to_accessibility(proximity_metres)

    closest = np.unravel_index(np.argmin(proximity_metres), proximity_metres.shape)
    farthest = np.unravel_index(np.argmax(proximity_metres), proximity_metres.shape)
    assert accessibility[closest] == pytest.approx(1.0)
    assert accessibility[farthest] == pytest.approx(0.0)


# --- #9 MAE / RMSE on normalized surfaces -------------------------------------


def test_errors_between_normalized_surfaces_are_bounded_by_one(calculator: MetricsCalculator) -> None:
    """Regression for thesis Table 6.1, Carabaña MAE = 718 on 'normalized' surfaces."""
    model = SurfaceNormalizer().normalize_surface(gradient_surface(0.0, 3000.0)).normalized_surface
    objective = proximity_to_accessibility(gradient_surface(120.0, 850.0)[::-1])

    metrics = calculator.calculate_metrics(model, objective, calculate_ssim=False, additional_metrics=False)

    assert 0.0 <= metrics.mae <= 1.0
    assert 0.0 <= metrics.rmse <= 1.0


def test_identical_surfaces_have_zero_error(calculator: MetricsCalculator) -> None:
    surface = gradient_surface(0.0, 1.0)

    metrics = calculator.calculate_metrics(
        surface, surface.copy(), calculate_ssim=False, additional_metrics=False
    )

    assert metrics.mae == pytest.approx(0.0)
    assert metrics.rmse == pytest.approx(0.0)


# --- #10 SSIM -------------------------------------------------------------------


def test_ssim_of_surface_with_itself_is_one(calculator: MetricsCalculator) -> None:
    surface = gradient_surface(0.0, 1.0)

    metrics = calculator.calculate_metrics(surface, surface.copy(), additional_metrics=False)

    assert metrics.ssim_score == pytest.approx(1.0)


def test_ssim_of_surface_with_its_inverse_is_negative(calculator: MetricsCalculator) -> None:
    surface = gradient_surface(0.0, 1.0)

    metrics = calculator.calculate_metrics(1.0 - surface, surface, additional_metrics=False)

    assert metrics.ssim_score < 0.0
