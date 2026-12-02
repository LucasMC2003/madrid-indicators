"""Model benchmark (stage 2 S8a, thesis §4.3.5, ADR-0006).

Synthetic case on the 1 km square of ``synthetic_inputs``: the fine nodes are two blobs of 100 people,
A around (200, 200) and B around (800, 700). Every POI sits next to blob A, so the objective surface
(1 - minmax(proximity)) is high around A and low around B. A model that puts everyone in A must beat a
model that puts everyone in B on all three metrics; a model equal to the fine nodes scores SSIM 1 and
MAE 0 in the KDE-vs-KDE addition.
"""

import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point

from engine.evaluation.model_benchmark import (
    EVALUATION,
    BenchmarkParams,
    ModelResult,
    benchmark_models,
    ground_truth,
    poi_coordinates,
)
from engine.evaluation.surfaces import make_grid
from engine.io import validate
from engine.schemas import get_spec

FINE_RUN, NEAR_RUN, FAR_RUN = "f" * 12, "a" * 12, "b" * 12
POIS = {"pharmacy": np.array([[150.0, 150.0], [250.0, 250.0]]), "school": np.array([[200.0, 120.0]])}


def single_node(run_id: str, xy: tuple[float, float], population: int) -> ModelResult:
    nodes = gpd.GeoDataFrame(
        {"node_id": ["n0"], "population": [population]}, geometry=[Point(xy)], crs="EPSG:25830"
    )
    return ModelResult(run_id=run_id, nodes=nodes, regions=None)


@pytest.fixture
def case(synthetic_inputs):
    fine = ModelResult(run_id=FINE_RUN, nodes=synthetic_inputs.fine_nodes, regions=None)
    total = int(synthetic_inputs.fine_nodes["population"].sum())
    near = single_node(NEAR_RUN, (200.0, 200.0), total)
    far = single_node(FAR_RUN, (800.0, 700.0), total)
    results = benchmark_models("28035", synthetic_inputs.boundary, fine, [near, far], POIS)
    return synthetic_inputs, fine, results


def value(results: pd.DataFrame, run_id: str, metric: str, label: str) -> float:
    row = results.query("model_run_id == @run_id and metric == @metric and label == @label")
    return row["value"].item()


def test_model_near_the_services_beats_the_far_one_against_the_ground_truth(case) -> None:
    _, _, results = case
    assert value(results, NEAR_RUN, "mae", "thesis") < value(results, FAR_RUN, "mae", "thesis")
    assert value(results, NEAR_RUN, "rmse", "thesis") < value(results, FAR_RUN, "rmse", "thesis")
    assert value(results, NEAR_RUN, "ssim", "thesis") > value(results, FAR_RUN, "ssim", "thesis")


def test_fine_nodes_are_benchmarked_against_the_ground_truth_but_not_against_themselves(case) -> None:
    _, _, results = case
    fine_rows = results[results["model_run_id"] == FINE_RUN]
    assert set(fine_rows["label"]) == {"thesis"}
    assert sorted(fine_rows["metric"]) == ["mae", "rmse", "ssim"]


def test_model_equal_to_the_fine_nodes_scores_perfectly_in_the_addition(synthetic_inputs) -> None:
    fine = ModelResult(run_id=FINE_RUN, nodes=synthetic_inputs.fine_nodes, regions=None)
    twin = ModelResult(run_id=NEAR_RUN, nodes=synthetic_inputs.fine_nodes.copy(), regions=None)
    results = benchmark_models("28035", synthetic_inputs.boundary, fine, [twin], POIS)
    assert value(results, NEAR_RUN, "ssim", "addition") == pytest.approx(1.0)
    assert value(results, NEAR_RUN, "mae", "addition") == pytest.approx(0.0, abs=1e-12)
    assert value(results, NEAR_RUN, "rmse", "addition") == pytest.approx(0.0, abs=1e-12)


def test_rows_satisfy_the_evaluation_results_contract(case) -> None:
    _, _, results = case
    assert set(results["evaluation"]) == {EVALUATION}
    assert set(results["cmun"]) == {"28035"}
    assert len(results) == 3 + 2 * 6  # fine: thesis; each model: thesis + addition
    validate(results.assign(run_id="c" * 12), get_spec("evaluation_results"))
    assert results["value"].map(math.isfinite).all()


def test_ground_truth_is_one_at_the_nodes_nearest_to_the_services(synthetic_inputs) -> None:
    grid = make_grid(synthetic_inputs.boundary, 100.0)
    surface = ground_truth(synthetic_inputs.fine_nodes, POIS, grid, BenchmarkParams())
    masked = surface.values[grid.mask]
    assert masked.min() == pytest.approx(0.0) and masked.max() == pytest.approx(1.0)
    near_cell = surface.values[2, 2]  # centre (250, 250), next to blob A and the POIs
    far_cell = surface.values[7, 8]  # centre (850, 750), blob B
    assert near_cell > 0.9 > 0.1 > far_cell


def test_benchmark_is_deterministic(synthetic_inputs) -> None:
    fine = ModelResult(run_id=FINE_RUN, nodes=synthetic_inputs.fine_nodes, regions=None)
    model = single_node(NEAR_RUN, (500.0, 500.0), 200)
    first = benchmark_models("28035", synthetic_inputs.boundary, fine, [model], POIS)
    second = benchmark_models("28035", synthetic_inputs.boundary, fine, [model], POIS)
    pd.testing.assert_frame_equal(first, second)


def test_poi_coordinates_take_pharmacies_and_schools_only() -> None:
    facilities = gpd.GeoDataFrame(
        {"kind": ["pharmacy", "school", "hospital", "school"]},
        geometry=[Point(0, 0), Point(1, 1), Point(2, 2), Point(3, 3)],
        crs="EPSG:25830",
    )
    pois = poi_coordinates(facilities)
    assert sorted(pois) == ["pharmacy", "school"]
    np.testing.assert_array_equal(pois["school"], [[1.0, 1.0], [3.0, 3.0]])


def test_poi_coordinates_fail_when_a_kind_is_missing() -> None:
    facilities = gpd.GeoDataFrame({"kind": ["pharmacy"]}, geometry=[Point(0, 0)], crs="EPSG:25830")
    with pytest.raises(ValueError, match="school"):
        poi_coordinates(facilities)


# --- real data ----------------------------------------------------------------------------------


@pytest.mark.data
def test_carabana_with_real_pois(raw_dir: Path, carabana_inputs) -> None:
    from engine.config import Settings
    from engine.io import read_table
    from engine.models.base import load_params
    from engine.models.kmeans import KMeansModel, KMeansParams
    from engine.models.schac2 import SCHAC2Model, SCHAC2Params

    try:
        facilities = read_table(get_spec("facilities"), settings=Settings())
    except FileNotFoundError:
        pytest.skip("facilities table not ingested (run `engine ingest`)")
    inputs = carabana_inputs
    fine = ModelResult(run_id=FINE_RUN, nodes=inputs.fine_nodes, regions=None)
    kmeans = KMeansModel(load_params(KMeansParams, cmun="28035")).run(inputs)
    schac2 = SCHAC2Model(load_params(SCHAC2Params, cmun="28035")).run(inputs)
    models = [
        ModelResult(run_id=NEAR_RUN, nodes=kmeans.nodes, regions=kmeans.regions),
        ModelResult(run_id=FAR_RUN, nodes=schac2.nodes, regions=schac2.regions),
    ]
    results = benchmark_models("28035", inputs.boundary, fine, models, poi_coordinates(facilities))
    assert len(results) == 3 + 2 * 6
    assert results["value"].map(math.isfinite).all()
    ssim = results[results["metric"] == "ssim"]["value"]
    assert ((ssim >= -1.0) & (ssim <= 1.0)).all()
