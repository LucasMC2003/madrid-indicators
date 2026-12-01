"""Stage 2 contracts and run ids (plan S0, ADR-0007)."""

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, box

from engine.io import ContractError, validate
from engine.runs import compute_run_id
from engine.schemas import get_spec

RUN = "0123456789ab"


def nodes(**overrides) -> gpd.GeoDataFrame:
    data = {
        "run_id": [RUN, RUN],
        "node_id": ["9000001XX0000A", "9000003XX0000C"],
        "cmun": ["28035", "28035"],
        "section_id": ["2803501001", "2803501001"],
        "land_use": ["V", None],
        "population": [10, 3],
        "area_m2": [4097.0, None],
    }
    data.update(overrides)
    return gpd.GeoDataFrame(data, geometry=[Point(480000, 4455000)] * 2, crs="EPSG:25830")


def test_population_nodes_accepts_valid_frame() -> None:
    validate(nodes(), get_spec("population_nodes"), cmun="28035")


@pytest.mark.parametrize(
    "bad",
    [{"population": [-1, 3]}, {"node_id": ["a", "a"]}, {"run_id": ["x", "x"]}, {"section_id": ["123", None]}],
)
def test_population_nodes_rejects_bad_rows(bad: dict) -> None:
    with pytest.raises(ContractError):
        validate(nodes(**bad), get_spec("population_nodes"), cmun="28035")


def test_population_nodes_must_be_points() -> None:
    frame = nodes().set_geometry([box(0, 0, 1, 1)] * 2)

    with pytest.raises(ContractError, match="Point"):
        validate(frame, get_spec("population_nodes"), cmun="28035")


def test_allocation_report_balances_census_population() -> None:
    report = pd.DataFrame(
        {
            "run_id": [RUN],
            "cmun": ["28035"],
            "section_id": ["2803501001"],
            "census_population": [2166],
            "allocated": [2160],
            "unallocated": [5],
            "method": ["dwellings"],
        }
    )

    with pytest.raises(ContractError, match="allocated"):
        validate(report, get_spec("allocation_report"), cmun="28035")


def test_evaluation_results_label_is_thesis_or_addition() -> None:
    results = pd.DataFrame(
        {
            "run_id": [RUN],
            "evaluation": ["model_benchmark"],
            "cmun": ["28035"],
            "model_run_id": [RUN],
            "metric": ["mae"],
            "value": [0.2],
            "label": ["other"],
        }
    )

    with pytest.raises(ContractError):
        validate(results, get_spec("evaluation_results"))


def test_run_id_is_stable_and_sensitive_to_every_input() -> None:
    base = dict(
        model="kmeans", params={"k": 5, "init": "kmeans++"}, seed=42, code_version="0.2.0", inputs="abc"
    )

    run_id = compute_run_id(**base)

    assert run_id == compute_run_id(**{**base, "params": {"init": "kmeans++", "k": 5}})
    assert len(run_id) == 12
    for change in [
        {"model": "schac2"},
        {"params": {"k": 6, "init": "kmeans++"}},
        {"seed": 7},
        {"code_version": "0.3.0"},
        {"inputs": "abd"},
    ]:
        assert compute_run_id(**{**base, **change}) != run_id


def test_model_runs_contract() -> None:
    runs = pd.DataFrame(
        {
            "run_id": [RUN],
            "model": ["kmeans"],
            "params_json": ['{"k": 5}'],
            "seed": [42],
            "code_version": ["0.2.0"],
            "inputs_manifest": ["abc"],
            "created": ["2026-12-02T10:00:00Z"],
        }
    )

    validate(runs, get_spec("model_runs"))


def test_recording_the_same_run_twice_keeps_one_row(tmp_path) -> None:
    from engine.config import Settings
    from engine.io import read_table
    from engine.runs import ModelRun, record_run

    settings = Settings(data_dir=tmp_path)
    run = ModelRun.create("kmeans", {"k": 5}, seed=42, inputs_manifest="abc")
    other = ModelRun.create("kmeans", {"k": 6}, seed=42, inputs_manifest="abc")

    record_run(run, settings)
    record_run(run, settings)
    record_run(other, settings)

    runs = read_table(get_spec("model_runs"), settings=settings)
    assert sorted(runs["run_id"]) == sorted([run.run_id, other.run_id])
