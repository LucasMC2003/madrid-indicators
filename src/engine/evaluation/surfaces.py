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
from shapely.geometry.base import BaseGeometry

Array = np.ndarray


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


def idw(points: Array, values: Array, grid: Grid, power: float = 2.0, k: int = 12) -> Surface:
    """Inverse distance weighting from ``points`` (n, 2) with ``values`` (n,) onto the masked cells.

    Exact at data points (a cell centre that coincides with a point takes its value). Uses the ``k``
    nearest points (``engine.spatial.knn``).
    """
    raise NotImplementedError("stage 2 S6")


def adaptive_kde(
    nodes: gpd.GeoDataFrame, regions: gpd.GeoDataFrame | None, grid: Grid, min_bandwidth_m: float = 50.0
) -> Surface:
    """Population density surface: one elliptical Gaussian kernel per node (thesis §4.3.5).

    Kernel orientation and axes come from the standard deviational ellipse of the node's region (joined
    by ``node_id``); nodes without a region use a circular kernel of ``min_bandwidth_m``. Each kernel
    integrates to the node's ``population`` (one scale for every model).
    """
    raise NotImplementedError("stage 2 S6")


def minmax(surface: Surface) -> Surface:
    """Min-max normalization of the masked cells to [0, 1]; a constant surface becomes 0."""
    raise NotImplementedError("stage 2 S6")


def proximity_to_accessibility(surface: Surface) -> Surface:
    """Objective surface F* = 1 - minmax(proximity) (thesis §4.3.5, CHANGELOG #1)."""
    raise NotImplementedError("stage 2 S6")
