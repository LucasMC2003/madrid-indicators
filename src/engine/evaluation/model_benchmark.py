"""Model benchmark (thesis §4.3.5, ADR-0006): population surfaces against a services "ground truth".

For one municipality:

* ``thesis``: the objective surface F* is the mean distance from each fine node's nucleus to its ``k``
  nearest pharmacies and schools (real POIs of the ``facilities`` table, CHANGELOG #2-#3), interpolated
  by IDW on a ``cell_m`` grid masked to the municipality and turned into accessibility with
  ``proximity_to_accessibility`` (normalize, then invert: CHANGELOG #1). Each model surface (the fine
  dasymetric run included) is ``minmax(adaptive_kde(nodes, regions))`` and is compared with F* by MAE,
  RMSE and SSIM.
* ``addition``: each model surface against the fine dasymetric surface, same metrics (a model equal to
  the fine nodes scores SSIM 1, MAE 0).

Rows have the ``evaluation_results`` columns except ``run_id``, which the pipeline adds.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry.base import BaseGeometry

from engine.evaluation import metrics
from engine.evaluation.surfaces import (
    Grid,
    Surface,
    adaptive_kde,
    idw,
    make_grid,
    minmax,
    proximity_to_accessibility,
)
from engine.indicators.proximity import mean_knn_distance
from engine.spatial import coordinates

EVALUATION = "model_benchmark"
POI_KINDS = ("pharmacy", "school")
METRICS = ("mae", "rmse", "ssim")
RESULT_COLUMNS = ["evaluation", "cmun", "model_run_id", "metric", "value", "label"]

Array = np.ndarray


@dataclass(frozen=True)
class BenchmarkParams:
    """Grid, proximity and surface parameters (thesis defaults)."""

    cell_m: float = 100.0
    poi_k: int = 5
    idw_power: float = 2.0
    idw_k: int = 12
    min_bandwidth_m: float = 50.0
    ssim_window: int = 7


@dataclass(frozen=True)
class ModelResult:
    """Nodes (``node_id``, ``population``, Point geometry) and optional regions of one model run."""

    run_id: str
    nodes: gpd.GeoDataFrame
    regions: gpd.GeoDataFrame | None = None


def poi_coordinates(facilities: gpd.GeoDataFrame, kinds: Sequence[str] = POI_KINDS) -> dict[str, Array]:
    """``{kind: (n, 2) xy}`` of the POIs of each kind; every kind must be present."""
    pois = {kind: coordinates(facilities[facilities["kind"] == kind]) for kind in kinds}
    missing = [kind for kind, xy in pois.items() if len(xy) == 0]
    if missing:
        raise ValueError(f"no facilities of kind {missing} for the proximity ground truth")
    return pois


def ground_truth(
    fine_nodes: gpd.GeoDataFrame, pois_by_type: Mapping[str, Array], grid: Grid, params: BenchmarkParams
) -> Surface:
    """F* = 1 - minmax(IDW of the mean k-nearest POI distance at the populated fine nuclei)."""
    populated = fine_nodes[fine_nodes["population"] > 0]
    if populated.empty:
        raise ValueError("the fine nodes have no population")
    points = coordinates(populated)
    proximity = mean_knn_distance(points, pois_by_type, k=params.poi_k)
    surface = idw(points, proximity, grid, power=params.idw_power, k=params.idw_k)
    return proximity_to_accessibility(surface)


def model_surface(model: ModelResult, grid: Grid, params: BenchmarkParams) -> Surface:
    """``minmax`` of the adaptive KDE of a model's nodes (regions shape the kernels when given)."""
    return minmax(adaptive_kde(model.nodes, model.regions, grid, min_bandwidth_m=params.min_bandwidth_m))


def benchmark_models(
    cmun: str,
    boundary: BaseGeometry,
    fine: ModelResult,
    models: Sequence[ModelResult],
    pois_by_type: Mapping[str, Array],
    params: BenchmarkParams | None = None,
) -> pd.DataFrame:
    """``evaluation_results`` rows (without ``run_id``) of the fine run and every model run."""
    params = params or BenchmarkParams()
    grid = make_grid(boundary, params.cell_m)
    reference = ground_truth(fine.nodes, pois_by_type, grid, params)
    fine_surface = model_surface(fine, grid, params)
    rows = _compare(cmun, fine.run_id, fine_surface, reference, "thesis", params)
    for model in models:
        surface = model_surface(model, grid, params)
        rows += _compare(cmun, model.run_id, surface, reference, "thesis", params)
        rows += _compare(cmun, model.run_id, surface, fine_surface, "addition", params)
    return pd.DataFrame(rows, columns=RESULT_COLUMNS)


def _compare(
    cmun: str, run_id: str, estimate: Surface, reference: Surface, label: str, params: BenchmarkParams
) -> list[tuple]:
    values = {
        "mae": metrics.mae(estimate, reference),
        "rmse": metrics.rmse(estimate, reference),
        "ssim": metrics.ssim(estimate, reference, window=params.ssim_window),
    }
    return [(EVALUATION, cmun, run_id, name, values[name], label) for name in METRICS]
