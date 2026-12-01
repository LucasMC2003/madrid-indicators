"""Masked MAE, RMSE and SSIM (stage 2 S6, REFACTOR_SPEC #9-#10)."""

import numpy as np
import pytest
from shapely.geometry import Polygon

from engine.evaluation.metrics import mae, rmse, ssim
from engine.evaluation.surfaces import Grid, Surface, make_grid, minmax, proximity_to_accessibility


@pytest.fixture(scope="module")
def grid() -> Grid:
    """40 x 40 cells of 100 m with the north-east corner removed."""
    return make_grid(Polygon([(0, 0), (4000, 0), (4000, 2000), (2000, 4000), (0, 4000)]), cell_m=100)


def structured(grid: Grid, low: float = 0.0, high: float = 1.0) -> Surface:
    x, y = np.meshgrid(np.linspace(0, 1, grid.nx), np.linspace(0, 1, grid.ny))
    unit = (np.sin(3 * x) + np.cos(2 * y) + 2) / 4
    unit = (unit - unit[grid.mask].min()) / (unit[grid.mask].max() - unit[grid.mask].min())
    return Surface(grid, np.where(grid.mask, low + unit * (high - low), np.nan))


def with_outside(surface: Surface, fill: float) -> Surface:
    return Surface(surface.grid, np.where(surface.grid.mask, surface.values, fill))


def test_identical_surfaces_have_zero_error(grid: Grid) -> None:
    surface = structured(grid)

    assert mae(surface, surface) == 0.0
    assert rmse(surface, surface) == 0.0


def test_mae_and_rmse_match_hand_computed_values() -> None:
    small = make_grid(Polygon([(0, 0), (200, 0), (200, 100), (0, 100)]), cell_m=100)
    estimate = Surface(small, np.array([[1.0, 4.0]]))
    reference = Surface(small, np.array([[0.0, 0.0]]))

    assert mae(estimate, reference) == pytest.approx(2.5)
    assert rmse(estimate, reference) == pytest.approx(np.sqrt(8.5))


def test_errors_between_normalized_surfaces_are_bounded_by_one(grid: Grid) -> None:
    """Regression for thesis Table 6.1, Carabaña MAE = 718 on 'normalized' surfaces."""
    model = minmax(structured(grid, 0.0, 3000.0))
    reverse = Surface(grid, 970.0 - structured(grid, 120.0, 850.0).values)
    objective = proximity_to_accessibility(reverse)

    assert 0.0 <= mae(model, objective) <= 1.0
    assert 0.0 <= rmse(model, objective) <= 1.0


def test_metrics_ignore_cells_outside_the_mask(grid: Grid) -> None:
    estimate, reference = structured(grid), minmax(structured(grid, 3.0, 9.0))
    reversed_reference = Surface(grid, np.where(grid.mask, 1.0 - reference.values, np.nan))

    baseline = (
        mae(estimate, reversed_reference),
        rmse(estimate, reversed_reference),
        ssim(estimate, reversed_reference),
    )
    for fill in (0.0, 999.0, -50.0):
        polluted = (
            mae(with_outside(estimate, fill), with_outside(reversed_reference, -fill)),
            rmse(with_outside(estimate, fill), with_outside(reversed_reference, -fill)),
            ssim(with_outside(estimate, fill), with_outside(reversed_reference, -fill)),
        )
        assert polluted == pytest.approx(baseline)


def test_ssim_of_a_surface_with_itself_is_one(grid: Grid) -> None:
    surface = structured(grid)

    assert ssim(surface, surface) == pytest.approx(1.0)


def test_ssim_of_a_surface_with_its_inverse_is_negative(grid: Grid) -> None:
    surface = structured(grid)
    inverse = Surface(grid, 1.0 - surface.values)

    assert ssim(inverse, surface) < 0.0


def test_ssim_is_symmetric(grid: Grid) -> None:
    a, b = structured(grid), Surface(grid, structured(grid).values ** 2)

    assert ssim(a, b) == pytest.approx(ssim(b, a))


def test_ssim_uses_only_windows_inside_the_mask() -> None:
    """A 3-cell-wide strip cannot host a 7 x 7 window, so there is nothing to average."""
    strip = make_grid(Polygon([(0, 0), (4000, 0), (4000, 300), (0, 300)]), cell_m=100)
    surface = Surface(strip, np.random.default_rng(0).random(strip.mask.shape))

    with pytest.raises(ValueError, match="window"):
        ssim(surface, surface)
    assert ssim(surface, surface, window=3) == pytest.approx(1.0)


def test_ssim_rejects_surfaces_on_different_grids(grid: Grid) -> None:
    other = make_grid(Polygon([(0, 0), (1000, 0), (1000, 1000), (0, 1000)]), cell_m=100)

    with pytest.raises(ValueError, match="grid"):
        ssim(structured(grid), structured(other))


def test_metrics_are_deterministic(grid: Grid) -> None:
    a, b = structured(grid), Surface(grid, structured(grid).values ** 2)

    assert ssim(a, b) == ssim(a, b)
    assert mae(a, b) == mae(a, b)
