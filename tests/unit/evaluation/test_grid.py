"""Masked grid shared by surfaces and benchmarks (stage 2 S0)."""

import numpy as np
from shapely.geometry import Polygon, box

from engine.evaluation.surfaces import make_grid


def test_grid_covers_bounds_with_square_cells() -> None:
    grid = make_grid(box(0, 0, 1000, 800), cell_m=100)

    assert (grid.nx, grid.ny) == (10, 8)
    assert grid.mask.all()


def test_grid_masks_cells_outside_the_boundary() -> None:
    triangle = Polygon([(0, 0), (1000, 0), (0, 1000)])

    grid = make_grid(triangle, cell_m=100)

    assert grid.mask[0, 0] and not grid.mask[-1, -1]
    assert 0.4 < grid.mask.mean() < 0.6


def test_centers_start_at_the_southern_row() -> None:
    centers = make_grid(box(0, 0, 200, 200), cell_m=100).centers()

    assert np.allclose(centers[0], [50, 50])
    assert np.allclose(centers[-1], [150, 150])
