"""Indicator benchmark (stage 2 S8b, thesis §3.7.2, fixes CHANGELOG #5).

Hand-computed case with d0 = 600 m. Target T = box(0, 0, 1000, 1000) (28035), neighbour N to its east
(28004), a far municipality F (28007). Hospitals H1 (400, 500) 60 beds, H2 (1300, 500) 40 beds and an
unreachable H3. Fine nodes of T: f1 (200, 500) 10 people [S1], f2 (800, 500) 30 [S2], f3 (100, 100) 20 [S1].
Dasymetric nodes of N: n1 (1200, 500) 50, n2 (1900, 900) 100.

Reachable from T: H1 (f1, f2, f3), H2 (f2). N lies within d0 of H2 → needed; F is not.
Reference 2SFCA: R1 = 60 / 60 = 1, R2 = 40 / (30 + 50) = 0.5 → A(f1, f2, f3) = (1, 1.5, 1).
Model M1: one node at (500, 500) with 60 people → R1 = 1, R2 = 40 / 50 → every fine node scores 1:
  MAE = 0.5 / 3, RMSE = sqrt(0.25 / 3), R² = 1 - 0.25 / (1 / 6) = -0.5.
Model M2: a (150, 300) = {f1, f3}, b (800, 500) = {f2}, 30 each → R1 = 1, R2 = 0.5 → (1, 1.5, 1): exact.
"""

import math

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point, box

from engine.evaluation.indicator_benchmark import (
    EVALUATION,
    DemandCoverageError,
    IndicatorRun,
    benchmark_indicators,
    holdout_results,
)
from engine.indicators.two_step_fca import E2SFCAParams, cost_matrix, enhanced_two_step_fca, weighted_capacity
from engine.io import validate
from engine.schemas import get_spec

FINE, M1, M2 = "f" * 12, "1" * 12, "2" * 12
S1, S2 = "2803501001", "2803501002"
PARAMS = E2SFCAParams(d0_m=600.0, beta_m=300.0, k=3)


def points(xy: list[tuple[float, float]]) -> list[Point]:
    return [Point(p) for p in xy]


def nodes(ids, xy, population, sections=None) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"node_id": ids, "population": population, "section_id": sections or [None] * len(ids)},
        geometry=points(xy),
        crs="EPSG:25830",
    )


@pytest.fixture
def world():
    municipalities = gpd.GeoDataFrame(
        {"cmun": ["28035", "28004", "28007"], "name": ["T", "N", "F"]},
        geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(10000, 0, 11000, 1000)],
        crs="EPSG:25830",
    )
    facilities = gpd.GeoDataFrame(
        {
            "facility_id": ["hospital:H1", "hospital:H2", "hospital:H3", "hospital:H4", "pharmacy:P1"],
            "kind": ["hospital", "hospital", "hospital", "hospital", "pharmacy"],
            "capacity": [60.0, 40.0, 10.0, None, None],
            "ownership": ["public", "private", "public", "public", None],
            "subtype": ["Hospitales Generales"] * 4 + [None],
        },
        geometry=points([(400, 500), (1300, 500), (5000, 5000), (450, 500), (500, 500)]),
        crs="EPSG:25830",
    )
    fine = IndicatorRun(
        FINE, nodes(["f1", "f2", "f3"], [(200, 500), (800, 500), (100, 100)], [10, 30, 20], [S1, S2, S1])
    )
    neighbours = {"28004": nodes(["n1", "n2"], [(1200, 500), (1900, 900)], [50, 100])}
    m1 = IndicatorRun(
        M1,
        nodes(["c0"], [(500, 500)], [60]),
        pd.DataFrame({"fine_node_id": ["f1", "f2", "f3"], "node_id": ["c0", "c0", "c0"]}),
    )
    m2 = IndicatorRun(
        M2,
        nodes(["a", "b"], [(150, 300), (800, 500)], [30, 30]),
        pd.DataFrame({"fine_node_id": ["f1", "f2", "f3"], "node_id": ["a", "b", "a"]}),
    )
    return municipalities, facilities, fine, neighbours, [m1, m2]


@pytest.fixture
def result(world):
    municipalities, facilities, fine, neighbours, models = world
    return benchmark_indicators("28035", fine, models, neighbours, municipalities, facilities, PARAMS)


def metric(results: pd.DataFrame, run_id: str, name: str) -> float:
    return results.query("model_run_id == @run_id and metric == @name")["value"].item()


def scores(accessibility: pd.DataFrame, run_id: str, indicator: str) -> pd.Series:
    rows = accessibility.query("model_run_id == @run_id and indicator == @indicator")
    return rows.set_index("node_id")["score"].sort_index()


def test_reference_2sfca_is_hand_computed(result) -> None:
    np.testing.assert_allclose(scores(result.accessibility, FINE, "2sfca"), [1.0, 1.5, 1.0])


def test_model_scores_are_written_for_its_own_nodes(result) -> None:
    np.testing.assert_allclose(scores(result.accessibility, M1, "2sfca"), [1.0])
    np.testing.assert_allclose(scores(result.accessibility, M2, "2sfca"), [1.0, 1.5])


def test_agreement_with_the_fine_reference_is_hand_computed(result) -> None:
    results = result.results
    assert metric(results, M1, "2sfca_mae") == pytest.approx(0.5 / 3)
    assert metric(results, M1, "2sfca_rmse") == pytest.approx(math.sqrt(0.25 / 3))
    assert metric(results, M1, "2sfca_r2") == pytest.approx(-0.5)
    assert metric(results, M2, "2sfca_mae") == pytest.approx(0.0)
    assert metric(results, M2, "2sfca_r2") == pytest.approx(1.0)
    assert metric(results, M2, "2sfca_spearman") == pytest.approx(1.0)
    assert math.isnan(metric(results, M1, "2sfca_spearman"))  # constant estimate


def test_section_ranking_uses_population_weighted_means(result) -> None:
    assert metric(result.results, M2, "2sfca_section_spearman") == pytest.approx(1.0)
    assert metric(result.results, M2, "2sfca_section_top_quartile_overlap") == pytest.approx(1.0)


def test_reference_e2sfca_equals_the_indicator_on_the_covered_demand(result, world) -> None:
    _, facilities, fine, neighbours, _ = world
    demand = pd.concat([fine.nodes, neighbours["28004"]], ignore_index=True)
    supply = facilities[(facilities["kind"] == "hospital") & facilities["capacity"].notna()]
    capacity = weighted_capacity(supply["capacity"], supply["ownership"], supply["subtype"], PARAMS)
    xy = np.column_stack([demand.geometry.x, demand.geometry.y])
    sxy = np.column_stack([supply.geometry.x, supply.geometry.y])
    _, expected = enhanced_two_step_fca(demand["population"], capacity, cost_matrix(xy, sxy), PARAMS)
    np.testing.assert_allclose(scores(result.accessibility, FINE, "e2sfca"), expected[:3])


def test_discrimination_is_reported_per_indicator_and_run(result) -> None:
    for run_id in (FINE, M1, M2):
        for indicator in ("2sfca", "e2sfca"):
            for name in ("cv", "gini", "range_ratio"):
                metric(result.results, run_id, f"{indicator}_{name}")
    assert metric(result.results, FINE, "2sfca_gini") > 0


def test_demand_coverage_lists_the_target_and_needed_neighbours(result) -> None:
    assert result.covered == ("28004", "28035")


def test_missing_dasymetric_run_of_a_needed_municipality_fails_with_the_list(world) -> None:
    municipalities, facilities, fine, _, models = world
    with pytest.raises(DemandCoverageError, match="28004"):
        benchmark_indicators("28035", fine, models, {}, municipalities, facilities, PARAMS)


def test_model_without_membership_is_scored_at_the_fine_node_locations(world) -> None:
    municipalities, facilities, fine, neighbours, _ = world
    twin = IndicatorRun(M1, fine.nodes.copy(), None)
    result = benchmark_indicators("28035", fine, [twin], neighbours, municipalities, facilities, PARAMS)
    assert metric(result.results, M1, "2sfca_mae") == pytest.approx(0.0)
    assert metric(result.results, M1, "e2sfca_mae") == pytest.approx(0.0)


def test_rows_satisfy_their_contracts(result) -> None:
    assert set(result.results["evaluation"]) == {EVALUATION}
    assert set(result.results["label"]) == {"thesis"}
    validate(result.results.assign(run_id="c" * 12), get_spec("evaluation_results"))
    access = result.accessibility.drop(columns="model_run_id").assign(run_id="c" * 12)
    validate(access[result.accessibility["model_run_id"] == M2], get_spec("accessibility"))


def test_benchmark_is_deterministic(world) -> None:
    municipalities, facilities, fine, neighbours, models = world
    first = benchmark_indicators("28035", fine, models, neighbours, municipalities, facilities, PARAMS)
    second = benchmark_indicators("28035", fine, models, neighbours, municipalities, facilities, PARAMS)
    pd.testing.assert_frame_equal(first.results, second.results)
    pd.testing.assert_frame_equal(first.accessibility, second.accessibility)


def test_holdout_rows_become_addition_evaluation_rows() -> None:
    holdout = pd.DataFrame(
        {
            "cmun": ["28004", "28004"],
            "proxy": ["dwellings", "landuse"],
            "metric": ["wape", "wape"],
            "value": [0.145, 0.358],
            "label": ["addition", "addition"],
        }
    )
    rows = holdout_results(holdout, model_run_id="d" * 12)
    assert list(rows["metric"]) == ["dwellings_wape", "landuse_wape"]
    assert set(rows["evaluation"]) == {"census_holdout"}
    validate(rows.assign(run_id="c" * 12), get_spec("evaluation_results"))
