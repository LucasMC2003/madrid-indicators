"""Stage 2 pipeline: model and evaluation assets keyed by run_id (plan stage 2 S9, ADR-0007).

Runs on the miniature raw tree of ``mini_settings`` (Carabaña sample: 3 parcels, one census section).
"""

import json

import click
import pytest
from typer.testing import CliRunner

from engine import model_pipeline
from engine.cli import app
from engine.config import Settings
from engine.io import read_table
from engine.model_pipeline import (
    MODELS,
    StageOneMissingError,
    latest_runs,
    run_evaluations,
    run_models,
)
from engine.pipeline import run_ingest
from engine.schemas import get_spec

AGGREGATED = ("kmeans", "schac2", "centroid", "weighted_centroid")


@pytest.fixture
def config_dir(tmp_path):
    """Model configs small enough for three parcels (the real ones ask for more nodes)."""
    directory = tmp_path / "configs"
    directory.mkdir()
    (directory / "kmeans.toml").write_text("k = 1\n")
    (directory / "schac2.toml").write_text("min_clusters = 1\nmax_clusters = 2\n")
    return directory


@pytest.fixture
def ingested(mini_settings: Settings) -> Settings:
    run_ingest(["28035"], settings=mini_settings)
    return mini_settings


@pytest.fixture
def modelled(ingested: Settings, config_dir) -> tuple[Settings, dict[str, str]]:
    return ingested, run_models("28035", settings=ingested, config_dir=config_dir)


def test_every_model_writes_nodes_and_is_registered(modelled) -> None:
    settings, runs = modelled
    assert set(runs) == set(MODELS)
    registry = read_table(get_spec("model_runs"), settings=settings).set_index("run_id")
    for model, run_id in runs.items():
        assert registry.loc[run_id, "model"] == model
        nodes = read_table(get_spec("population_nodes"), run_id=run_id, cmun="28035", settings=settings)
        assert nodes["population"].sum() > 0


def test_aggregated_models_reference_the_fine_run(modelled) -> None:
    settings, runs = modelled
    fine_nodes = read_table(
        get_spec("population_nodes"), run_id=runs["dasymetric_landuse"], cmun="28035", settings=settings
    )
    for model in AGGREGATED:
        membership = read_table(
            get_spec("node_membership"), run_id=runs[model], cmun="28035", settings=settings
        )
        assert set(membership["fine_run_id"]) == {runs["dasymetric_landuse"]}
        assert set(membership["fine_node_id"]) == set(fine_nodes["node_id"])
        params = json.loads(
            read_table(get_spec("model_runs"), settings=settings)
            .set_index("run_id")
            .loc[runs[model], "params_json"]
        )
        assert params["fine_run_id"] == runs["dasymetric_landuse"]


def test_dasymetric_runs_write_their_allocation_report(modelled) -> None:
    settings, runs = modelled
    for model in ("dasymetric_landuse", "dasymetric_dwellings"):
        report = read_table(
            get_spec("allocation_report"), run_id=runs[model], cmun="28035", settings=settings
        )
        assert report["census_population"].sum() == report["allocated"].sum() + report["unallocated"].sum()


def test_model_runs_are_deterministic(modelled, config_dir) -> None:
    settings, runs = modelled
    first = {
        m: read_table(get_spec("population_nodes"), run_id=r, cmun="28035", settings=settings)
        for m, r in runs.items()
    }
    again = run_models("28035", settings=settings, config_dir=config_dir)
    assert again == runs
    for model, run_id in again.items():
        nodes = read_table(get_spec("population_nodes"), run_id=run_id, cmun="28035", settings=settings)
        assert nodes.equals(first[model])


def test_fine_model_is_configurable(ingested: Settings, config_dir) -> None:
    runs = run_models(
        "28035",
        ["dasymetric_dwellings", "kmeans"],
        fine="dasymetric_dwellings",
        settings=ingested,
        config_dir=config_dir,
    )
    membership = read_table(
        get_spec("node_membership"), run_id=runs["kmeans"], cmun="28035", settings=ingested
    )
    assert set(membership["fine_run_id"]) == {runs["dasymetric_dwellings"]}


def test_unknown_model_is_rejected(ingested: Settings) -> None:
    with pytest.raises(ValueError, match="unknown model"):
        run_models("28035", ["voronoi"], settings=ingested)


def test_models_need_a_complete_stage_one_manifest(mini_settings: Settings) -> None:
    with pytest.raises(StageOneMissingError, match="28035"):
        run_models("28035", settings=mini_settings)


def test_models_manifest_records_run_ids(modelled) -> None:
    settings, runs = modelled
    manifests = sorted(settings.manifest_dir.glob("*-models.json"))
    document = json.loads(manifests[-1].read_text())
    assert document["stage"] == "models"
    assert document["reports"]["runs"]["28035"] == runs


def test_latest_runs_pick_the_runs_with_nodes_of_the_municipality(modelled) -> None:
    settings, runs = modelled
    assert latest_runs("28035", settings=settings) == runs


def test_evaluations_write_results_accessibility_and_demand_coverage(modelled) -> None:
    settings, runs = modelled
    evaluations = run_evaluations("28035", settings=settings)
    assert set(evaluations) == {"model_benchmark", "indicator_benchmark", "census_holdout"}

    benchmark = read_table(
        get_spec("evaluation_results"), run_id=evaluations["model_benchmark"], settings=settings
    )
    assert set(benchmark["model_run_id"]) == {runs[m] for m in MODELS}
    indicators = read_table(
        get_spec("evaluation_results"), run_id=evaluations["indicator_benchmark"], settings=settings
    )
    assert runs["kmeans"] in set(indicators["model_run_id"])

    registry = read_table(get_spec("model_runs"), settings=settings).set_index("run_id")
    params = json.loads(registry.loc[evaluations["indicator_benchmark"], "params_json"])
    assert params["covered"] == ["28035"]
    assert params["cmun"] == "28035"
    access_runs = params["accessibility_runs"]
    assert set(access_runs) == {runs[m] for m in MODELS}
    access = read_table(
        get_spec("accessibility"), run_id=access_runs[runs["kmeans"]], cmun="28035", settings=settings
    )
    assert set(access["indicator"]) == {"2sfca", "e2sfca"}

    manifest = json.loads(sorted(settings.manifest_dir.glob("*-evaluate.json"))[-1].read_text())
    assert manifest["reports"]["demand_coverage"]["28035"] == ["28035"]


def test_evaluations_are_deterministic(modelled) -> None:
    settings, _ = modelled
    first = run_evaluations("28035", ["model_benchmark"], settings=settings)
    table = read_table(get_spec("evaluation_results"), run_id=first["model_benchmark"], settings=settings)
    second = run_evaluations("28035", ["model_benchmark"], settings=settings)
    assert first == second
    again = read_table(get_spec("evaluation_results"), run_id=second["model_benchmark"], settings=settings)
    assert again.equals(table)


def test_evaluations_need_model_runs(ingested: Settings) -> None:
    with pytest.raises(ValueError, match="dasymetric_landuse"):
        run_evaluations("28035", settings=ingested)


# --- CLI ----------------------------------------------------------------------------------------

runner = CliRunner()


@pytest.fixture
def env(ingested: Settings, config_dir, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("ENGINE_DATA_DIR", str(ingested.data_dir))
    monkeypatch.setenv("ENGINE_REFERENCE_DIR", str(ingested.reference_dir))
    monkeypatch.setattr(model_pipeline, "CONFIG_DIR", config_dir)
    return ingested


def test_cli_model_evaluate_and_runs(env: Settings) -> None:
    result = runner.invoke(
        app, ["model", "--muni", "28035", "--model", "dasymetric_landuse", "--model", "centroid"]
    )
    assert result.exit_code == 0, result.output
    assert "centroid" in result.output

    result = runner.invoke(app, ["evaluate", "--muni", "28035", "--evaluation", "model_benchmark"])
    assert result.exit_code == 0, result.output
    assert "model_benchmark" in result.output

    result = runner.invoke(app, ["runs"])
    assert result.exit_code == 0, result.output
    assert "dasymetric_landuse" in result.output and "model_benchmark" in result.output


def test_cli_reports_missing_stage_one_cleanly(mini_settings: Settings, monkeypatch) -> None:
    monkeypatch.setenv("ENGINE_DATA_DIR", str(mini_settings.data_dir))
    result = runner.invoke(app, ["model", "--muni", "28035"])
    assert result.exit_code == 1
    assert "engine ingest" in result.output


def test_evaluations_reject_an_aggregated_model_as_fine_reference(modelled) -> None:
    settings, _ = modelled
    with pytest.raises(ValueError, match="fine model must be one of"):
        run_evaluations("28035", fine="kmeans", settings=settings)


def test_neighbour_lookup_does_not_read_nodes_to_test_membership(modelled, monkeypatch) -> None:
    settings, _ = modelled
    neighbours = model_pipeline._FineNodes("dasymetric_landuse", exclude="28004", settings=settings)
    monkeypatch.setattr(model_pipeline, "_read_nodes", lambda *a: pytest.fail("nodes read for `in`"))
    assert "28035" in neighbours
    assert "28007" not in neighbours


def test_aggregated_models_are_skipped_above_max_nodes(ingested: Settings, config_dir) -> None:
    runs = run_models("28035", ["kmeans"], settings=ingested, config_dir=config_dir, max_nodes=1)
    assert set(runs) == {"dasymetric_landuse"}


def test_cli_model_all_runs_every_ingested_municipality(env: Settings) -> None:
    result = runner.invoke(app, ["model", "--all", "--model", "dasymetric_landuse", "--max-nodes", "1"])
    assert result.exit_code == 0, result.output
    assert "28035" in result.output and "dasymetric_landuse" in result.output


def test_cli_model_requires_muni_or_all(env: Settings) -> None:
    result = runner.invoke(app, ["model"])
    assert result.exit_code != 0
    # Rich styles the help on CI (GITHUB_ACTIONS forces a terminal); compare the plain text.
    assert "--muni" in click.unstyle(result.output)
