"""Continuous surfaces on a masked grid (thesis §4.3.5). Implemented in stage 2 S6.

Conventions shared by S6 (implementation) and S8 (benchmarks):
* ``Grid``: square cells of ``cell_m`` metres; row 0 is the **southern** row; ``mask[r, c]`` is True when
  the cell centre lies inside the municipality boundary.
* ``Surface.values``: float array ``(ny, nx)``; cells outside the mask are ``NaN``.
"""

from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient

from engine.spatial import coordinates, knn

Array = np.ndarray

_CHUNK_CELLS = 2_000_000  # nodes x cells evaluated per block of the KDE (bounds memory)


@dataclass(frozen=True)
class Grid:
    x0: float
    y0: float
    cell_m: float
    nx: int
    ny: int
    mask: Array

    def centers(self) -> Array:
        """(ny * nx, 2) cell centres, row-major from the southern row."""
        xs = self.x0 + (np.arange(self.nx) + 0.5) * self.cell_m
        ys = self.y0 + (np.arange(self.ny) + 0.5) * self.cell_m
        gx, gy = np.meshgrid(xs, ys)
        return np.column_stack([gx.ravel(), gy.ravel()])


@dataclass(frozen=True)
class Surface:
    grid: Grid
    values: Array


def make_grid(boundary: BaseGeometry, cell_m: float = 100.0) -> Grid:
    """Grid covering the bounds of ``boundary``, masked to the cells whose centre is inside it."""
    minx, miny, maxx, maxy = boundary.bounds
    nx = max(1, int(np.ceil((maxx - minx) / cell_m)))
    ny = max(1, int(np.ceil((maxy - miny) / cell_m)))
    grid = Grid(x0=minx, y0=miny, cell_m=cell_m, nx=nx, ny=ny, mask=np.zeros((ny, nx), dtype=bool))
    centers = grid.centers()
    inside = shapely.contains_xy(boundary, centers[:, 0], centers[:, 1])
    return Grid(x0=minx, y0=miny, cell_m=cell_m, nx=nx, ny=ny, mask=inside.reshape(ny, nx))


def _scatter(grid: Grid, flat: Array) -> Surface:
    """Surface with ``flat`` (one value per masked cell, row-major) and NaN elsewhere."""
    values = np.full(grid.mask.shape, np.nan)
    values[grid.mask] = flat
    return Surface(grid, values)


def idw(points: Array, values: Array, grid: Grid, power: float = 2.0, k: int = 12) -> Surface:
    """Inverse distance weighting from ``points`` (n, 2) with ``values`` (n,) onto the masked cells.

    Exact at data points (a cell centre that coincides with a point takes its value). Uses the ``k``
    nearest points (``engine.spatial.knn``) with weights ``1 / d**power``. Cells outside the mask are NaN.
    """
    values = np.asarray(values, dtype=float)
    centers = grid.centers()[grid.mask.ravel()]
    distances, indices = knn(centers, np.asarray(points, dtype=float), k)
    coincident = distances == 0.0
    with np.errstate(divide="ignore"):
        weights = np.where(coincident, 0.0, 1.0 / distances**power)
    neighbour_values = values[indices]
    interpolated = (weights * neighbour_values).sum(axis=1) / np.where(
        coincident.any(axis=1), 1.0, weights.sum(axis=1)
    )
    # exact at data points: the mean of the coincident point values (duplicates share a location)
    exact = coincident.any(axis=1)
    hits = coincident.sum(axis=1)
    interpolated[exact] = (coincident * neighbour_values).sum(axis=1)[exact] / hits[exact]
    return _scatter(grid, interpolated)


def _ring_moments(ring: Array) -> Array:
    """(area, Sx, Sy, Sxx, Syy, Sxy) of the signed region enclosed by a closed ring (Green's theorem)."""
    x0, y0 = ring[:-1, 0], ring[:-1, 1]
    x1, y1 = ring[1:, 0], ring[1:, 1]
    cross = x0 * y1 - x1 * y0
    area = cross.sum() / 2.0
    sx = ((x0 + x1) * cross).sum() / 6.0
    sy = ((y0 + y1) * cross).sum() / 6.0
    sxx = ((x0**2 + x0 * x1 + x1**2) * cross).sum() / 12.0
    syy = ((y0**2 + y0 * y1 + y1**2) * cross).sum() / 12.0
    sxy = ((x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * cross).sum() / 24.0
    return np.array([area, sx, sy, sxx, syy, sxy])


def region_covariance(region: BaseGeometry) -> tuple[Array, Array] | None:
    """Centroid and covariance matrix of the area distribution of a (multi)polygon.

    This is the standard deviational ellipse of the region treated as a uniform distribution of points:
    the exact area moments (shoelace / Green), with holes subtracted and no random sampling. The ellipse
    semi-axes are the square roots of the covariance eigenvalues (1 sigma). ``None`` for an empty or
    zero-area region.
    """
    if region is None or region.is_empty:
        return None
    parts = region.geoms if isinstance(region, MultiPolygon) else [region]
    origin = np.array(region.representative_point().coords[0])
    total = np.zeros(6)
    for part in parts:
        if not isinstance(part, Polygon) or part.is_empty:
            continue
        part = orient(part, sign=1.0)
        total += _ring_moments(np.asarray(part.exterior.coords) - origin)
        for hole in part.interiors:
            total += _ring_moments(np.asarray(hole.coords) - origin)
    area = total[0]
    if area <= 0.0:
        return None
    mean = total[1:3] / area
    covariance = np.array(
        [
            [total[3] / area - mean[0] ** 2, total[5] / area - mean[0] * mean[1]],
            [total[5] / area - mean[0] * mean[1], total[4] / area - mean[1] ** 2],
        ]
    )
    return mean + origin, covariance


def _kernel_precisions(
    nodes: gpd.GeoDataFrame, regions: gpd.GeoDataFrame | None, min_bandwidth_m: float
) -> tuple[Array, Array]:
    """Per-node kernel covariance (n, 2, 2) from the SDE of its region, floored at ``min_bandwidth_m``."""
    floor = min_bandwidth_m**2
    covariances = np.broadcast_to(np.eye(2) * floor, (len(nodes), 2, 2)).copy()
    if regions is None or len(regions) == 0:
        return covariances
    by_id = regions.set_index("node_id").geometry if "node_id" in regions.columns else regions.geometry
    position = {node_id: i for i, node_id in enumerate(nodes["node_id"])}
    for node_id, geometry in by_id.items():
        i = position.get(node_id)
        moments = None if i is None else region_covariance(geometry)
        if moments is None:
            continue
        eigenvalues, eigenvectors = np.linalg.eigh(moments[1])
        axes = np.maximum(eigenvalues, floor)  # each axis variance bounded below by min_bandwidth_m**2
        covariances[i] = (eigenvectors * axes) @ eigenvectors.T
    return covariances


def adaptive_kde(
    nodes: gpd.GeoDataFrame, regions: gpd.GeoDataFrame | None, grid: Grid, min_bandwidth_m: float = 50.0
) -> Surface:
    """Population density surface: one elliptical Gaussian kernel per node (thesis §4.3.5).

    Kernel orientation and axes come from the standard deviational ellipse of the node's region (joined
    by ``node_id``); nodes without a region use a circular kernel of ``min_bandwidth_m``. Each kernel
    integrates to the node's ``population`` (one scale for every model).

    The SDE is the exact area-moment covariance of the region polygon (see ``region_covariance``); its
    eigenvalues are floored at ``min_bandwidth_m ** 2``. The returned values are densities (people per
    m^2), so ``values.sum() * cell_m ** 2`` recovers the population when the kernels fit in the grid.
    Evaluation is vectorized over nodes x masked cells in blocks, skipping nodes with zero population.
    """
    population = nodes["population"].to_numpy(dtype=float)
    keep = population > 0
    centres = coordinates(nodes)[keep]
    covariances = _kernel_precisions(nodes, regions, min_bandwidth_m)[keep]
    population = population[keep]
    cells = grid.centers()[grid.mask.ravel()]
    density = np.zeros(len(cells))
    if len(population):
        determinant = np.linalg.det(covariances)
        inverse = np.linalg.inv(covariances)
        scale = population / (2.0 * np.pi * np.sqrt(determinant))
        step = max(1, _CHUNK_CELLS // max(len(cells), 1))
        for start in range(0, len(population), step):
            block = slice(start, start + step)
            delta = cells[None, :, :] - centres[block, None, :]
            quad = np.einsum("nci,nij,ncj->nc", delta, inverse[block], delta)
            density += (scale[block, None] * np.exp(-0.5 * quad)).sum(axis=0)
    return _scatter(grid, density)


def minmax(surface: Surface) -> Surface:
    """Min-max normalization of the masked cells to [0, 1]; a constant surface becomes 0."""
    mask = surface.grid.mask
    masked = surface.values[mask]
    low, high = float(masked.min()), float(masked.max())
    span = high - low
    scaled = np.zeros_like(masked) if span <= 0.0 else (masked - low) / span
    return _scatter(surface.grid, scaled)


def proximity_to_accessibility(surface: Surface) -> Surface:
    """Objective surface F* = 1 - minmax(proximity) (thesis §4.3.5, CHANGELOG #1).

    Normalization comes before the inversion (the legacy code inverted metres). A constant proximity
    surface normalizes to 0 and therefore inverts to 1 everywhere.
    """
    normalized = minmax(surface)
    return Surface(normalized.grid, 1.0 - normalized.values)
