"""``engine export``: silver tables → public marts → immutable data version (plan stage 3, T1b).

Runs on the miniature raw tree of ``mini_settings`` (Carabaña sample, one census section).
"""

import json

import pytest
from typer.testing import CliRunner

from engine.cli import app
from engine.config import Settings
from engine.export.build import build_marts
from engine.model_pipeline import run_models
from engine.pipeline import run_ingest

runner = CliRunner()


@pytest.fixture
def modelled(mini_settings: Settings, tmp_path) -> Settings:
    config_dir = tmp_path / "configs"
    config_dir.mkdir()
    (config_dir / "kmeans.toml").write_text("k = 1\n")
    run_ingest(["28035"], settings=mini_settings)
    run_models("28035", ["dasymetric_landuse", "kmeans"], settings=mini_settings, config_dir=config_dir)
    return mini_settings


def test_build_marts_for_one_municipality(modelled: Settings) -> None:
    marts = build_marts(["28035"], settings=modelled)
    assert marts.scope == "partial"
    assert marts.municipalities["cmun"].tolist() == ["28035"]
    assert (marts.sections["cmun"] == "28035").all()
    assert marts.sections["e2sfca"].notna().any()
    assert set(marts.zbs["zbs_code"]) <= {"038", "201", "279"}
    assert "dasymetric_landuse" in marts.runs
    assert marts.municipalities.loc[0, "models_available"] == ["kmeans"]
    assert not {"node_id", "x", "y"} & set(marts.sections.columns)


def test_build_requires_a_fine_run(mini_settings: Settings) -> None:
    run_ingest(["28035"], settings=mini_settings)
    with pytest.raises(FileNotFoundError, match="dasymetric_landuse"):
        build_marts(["28035"], settings=mini_settings)


def test_cli_export_writes_a_version(modelled: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENGINE_DATA_DIR", str(modelled.data_dir))
    monkeypatch.setenv("ENGINE_REFERENCE_DIR", str(modelled.reference_dir))
    result = runner.invoke(app, ["export", "--muni", "28035", "--version", "test", "--no-tiles"])
    assert result.exit_code == 0, result.output
    folder = modelled.data_dir / "public" / "test"
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["municipalities"] == ["28035"]
    assert (folder / "sheets/municipalities/28035.json").is_file()
    again = runner.invoke(app, ["export", "--muni", "28035", "--version", "test", "--no-tiles"])
    assert again.exit_code == 1 and "immutable" in again.output
