"""IDW, adaptive KDE, min-max and the proximity-to-accessibility inversion (stage 2 S6)."""

import time

import geopandas as gpd
import numpy as np
import pytest
from shapely.affinity import rotate
from shapely.geometry import Point, box

from engine.evaluation.surfaces import (
    Grid,
    Surface,
    adaptive_kde,
    idw,
    make_grid,
    minmax,
    proximity_to_accessibility,
)

CELL_AREA = 100.0 * 100.0


def full_grid(n: int = 40) -> Grid:
    return Grid(x0=0.0, y0=0.0, cell_m=1.0, nx=n, ny=n, mask=np.ones((n, n), dtype=bool))


def gradient_surface(low: float, high: float, n: int = 40) -> Surface:
    """Smooth surface with spatial structure, values in [low, high]."""
    x, y = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
    unit = (np.sin(3 * x) + np.cos(2 * y) + 2) / 4
    unit = (unit - unit.min()) / (unit.max() - unit.min())
    return Surface(full_grid(n), low + unit * (high - low))


def nodes_frame(rows: list[tuple[str, float, float, int]]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"node_id": [r[0] for r in rows], "population": [r[3] for r in rows]},
        geometry=[Point(r[1], r[2]) for r in rows],
        crs="EPSG:25830",
    )


def regions_frame(items: dict[str, object]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame({"node_id": list(items)}, geometry=list(items.values()), crs="EPSG:25830")


def at(surface: Surface, x: float, y: float) -> float:
    grid = surface.grid
    return float(surface.values[int((y - grid.y0) // grid.cell_m), int((x - grid.x0) // grid.cell_m)])


# --- IDW --------------------------------------------------------------------------------------------


def test_idw_matches_hand_computed_weights_on_three_points() -> None:
    grid = make_grid(box(0, 0, 100, 100), cell_m=100)  # one cell centred at (50, 50)
    points = np.array([[50.0, 0.0], [50.0, 150.0], [250.0, 50.0]])  # distances 50, 100, 200
    values = np.array([3.0, 9.0, 1.0])

    all_three = idw(points, values, grid, power=2.0, k=3)
    nearest_two = idw(points, values, grid, power=2.0, k=2)

    assert all_three.values[0, 0] == pytest.approx((3 * 4 + 9 * 1 + 1 * 0.25) / 5.25)
    assert nearest_two.values[0, 0] == pytest.approx((3 * 4 + 9 * 1) / 5.0)


def test_idw_is_exact_at_data_points() -> None:
    grid = make_grid(box(0, 0, 300, 300), cell_m=100)
    points = np.array([[50.0, 50.0], [250.0, 250.0], [150.0, 250.0]])
    values = np.array([7.0, -2.0, 11.0])

    surface = idw(points, values, grid, k=3)

    assert at(surface, 50, 50) == 7.0
    assert at(surface, 250, 250) == -2.0
    assert at(surface, 150, 250) == 11.0


def test_idw_only_fills_masked_cells(masked_grid: Grid) -> None:
    surface = idw(np.array([[100.0, 100.0], [500.0, 300.0]]), np.array([1.0, 2.0]), masked_grid, k=2)

    assert np.isfinite(surface.values[masked_grid.mask]).all()
    assert np.isnan(surface.values[~masked_grid.mask]).all()
    assert (~masked_grid.mask).any()


def test_idw_stays_within_the_range_of_the_data(masked_grid: Grid) -> None:
    rng = np.random.default_rng(0)
    points = rng.uniform(0, 800, size=(30, 2))
    values = rng.uniform(5, 15, size=30)

    surface = idw(points, values, masked_grid, k=5)

    assert np.nanmin(surface.values) >= 5 and np.nanmax(surface.values) <= 15


def test_idw_with_fewer_points_than_k_uses_all_of_them() -> None:
    grid = make_grid(box(0, 0, 200, 100), cell_m=100)

    surface = idw(np.array([[50.0, 50.0], [150.0, 50.0]]), np.array([0.0, 10.0]), grid, k=12)

    assert surface.values[0, 0] == 0.0 and surface.values[0, 1] == 10.0


# --- adaptive KDE ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def big_grid() -> Grid:
    return make_grid(box(0, 0, 4000, 4000), cell_m=100)


def mass(surface: Surface) -> float:
    return float(np.nansum(surface.values) * surface.grid.cell_m**2)


def test_kde_mass_equals_population_for_circular_and_elliptical_kernels(big_grid: Grid) -> None:
    nodes = nodes_frame([("a", 1500, 2000, 100), ("b", 2600, 2000, 40), ("c", 2000, 3000, 60)])
    regions = regions_frame({"a": box(1100, 1850, 1900, 2150), "b": box(2500, 1000, 2700, 2900)})

    surface = adaptive_kde(nodes, regions, big_grid, min_bandwidth_m=150.0)

    assert mass(surface) == pytest.approx(200.0, rel=0.02)  # "c" has no region: circular fallback


def test_kde_is_elongated_along_an_elongated_region(big_grid: Grid) -> None:
    nodes = nodes_frame([("a", 2000, 2000, 100)])
    regions = regions_frame({"a": box(1400, 1900, 2600, 2100)})  # 1200 m east-west, 200 m north-south

    surface = adaptive_kde(nodes, regions, big_grid, min_bandwidth_m=50.0)

    assert at(surface, 2350, 2050) > 5 * at(surface, 2050, 2350)


def test_kde_follows_the_orientation_of_a_rotated_region(big_grid: Grid) -> None:
    rotated = rotate(box(1400, 1900, 2600, 2100), 45, origin=(2000, 2000))
    nodes = nodes_frame([("a", 2000, 2000, 100)])

    surface = adaptive_kde(nodes, regions_frame({"a": rotated}), big_grid, min_bandwidth_m=50.0)

    along, across = at(surface, 2250, 2250), at(surface, 2250, 1750)
    assert along > 5 * across


def test_kde_without_region_is_circular(big_grid: Grid) -> None:
    nodes = nodes_frame([("a", 2050, 2050, 100)])

    surface = adaptive_kde(nodes, None, big_grid, min_bandwidth_m=200.0)

    assert at(surface, 2350, 2050) == pytest.approx(at(surface, 2050, 2350))
    assert at(surface, 2050, 2050) == pytest.approx(100 / (2 * np.pi * 200.0**2) * 1.0, rel=1e-6)


def test_kde_bandwidth_is_bounded_below(big_grid: Grid) -> None:
    tiny = box(1990, 1990, 2010, 2010)
    nodes = nodes_frame([("a", 2050, 2050, 100)])

    surface = adaptive_kde(nodes, regions_frame({"a": tiny}), big_grid, min_bandwidth_m=200.0)

    assert at(surface, 2050, 2050) <= 100 / (2 * np.pi * 200.0**2) * 1.0001


def test_kde_ignores_zero_population_nodes(big_grid: Grid) -> None:
    nodes = nodes_frame([("a", 2000, 2000, 0)])

    surface = adaptive_kde(nodes, None, big_grid)

    assert np.nansum(surface.values) == 0.0


def test_kde_only_fills_masked_cells(masked_grid: Grid) -> None:
    surface = adaptive_kde(nodes_frame([("a", 300, 300, 10)]), None, masked_grid, min_bandwidth_m=100.0)

    assert np.isnan(surface.values[~masked_grid.mask]).all()
    assert np.isfinite(surface.values[masked_grid.mask]).all()


def test_kde_is_deterministic(masked_grid: Grid) -> None:
    nodes = nodes_frame([("a", 300, 300, 10), ("b", 700, 200, 5)])
    regions = regions_frame({"a": box(100, 200, 500, 400)})

    first = adaptive_kde(nodes, regions, masked_grid)
    second = adaptive_kde(nodes, regions, masked_grid)

    assert np.array_equal(first.values, second.values, equal_nan=True)


@pytest.mark.slow
def test_kde_budget_500_nodes_on_a_100_by_100_grid() -> None:
    grid = make_grid(box(0, 0, 10000, 10000), cell_m=100)
    rng = np.random.default_rng(3)
    xy = rng.uniform(500, 9500, size=(500, 2))
    nodes = nodes_frame([(f"n{i}", x, y, 20) for i, (x, y) in enumerate(xy)])
    regions = regions_frame({f"n{i}": box(x - 200, y - 80, x + 200, y + 80) for i, (x, y) in enumerate(xy)})

    start = time.perf_counter()
    surface = adaptive_kde(nodes, regions, grid)
    elapsed = time.perf_counter() - start

    assert grid.mask.sum() == 100 * 100
    assert elapsed < 5.0
    assert mass(surface) == pytest.approx(10000, rel=0.1)  # kernels near the edge lose some mass


# --- min-max and inversion ---------------------------------------------------------------------------


def test_minmax_maps_surface_onto_unit_interval() -> None:
    result = minmax(gradient_surface(120.0, 850.0))

    assert np.nanmin(result.values) == pytest.approx(0.0)
    assert np.nanmax(result.values) == pytest.approx(1.0)


def test_minmax_of_constant_surface_is_zero() -> None:
    result = minmax(Surface(full_grid(), np.full((40, 40), 7.0)))

    assert np.all(result.values == 0.0)


def test_minmax_ignores_cells_outside_the_mask(masked_grid: Grid) -> None:
    values = np.where(
        masked_grid.mask, np.linspace(10, 20, masked_grid.mask.size).reshape(masked_grid.mask.shape), np.nan
    )

    result = minmax(Surface(masked_grid, values))

    assert np.nanmin(result.values) == 0.0 and np.nanmax(result.values) == 1.0
    assert np.isnan(result.values[~masked_grid.mask]).all()


def test_accessibility_from_proximity_in_metres_lies_in_unit_interval() -> None:
    accessibility = proximity_to_accessibility(gradient_surface(120.0, 850.0))

    assert np.nanmin(accessibility.values) == pytest.approx(0.0)
    assert np.nanmax(accessibility.values) == pytest.approx(1.0)


def test_accessibility_is_highest_where_services_are_closest() -> None:
    proximity = gradient_surface(120.0, 850.0)

    accessibility = proximity_to_accessibility(proximity)

    closest = np.unravel_index(np.argmin(proximity.values), proximity.values.shape)
    farthest = np.unravel_index(np.argmax(proximity.values), proximity.values.shape)
    assert accessibility.values[closest] == pytest.approx(1.0)
    assert accessibility.values[farthest] == pytest.approx(0.0)


def test_accessibility_of_constant_proximity_is_one_after_inverting_zeros() -> None:
    result = proximity_to_accessibility(Surface(full_grid(), np.full((40, 40), 300.0)))

    assert np.all(result.values == 1.0)
