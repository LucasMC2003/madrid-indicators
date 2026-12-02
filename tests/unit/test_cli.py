"""Command-line interface (plan S5b)."""

import click
import pytest
from typer.testing import CliRunner

from engine.cli import app
from engine.config import Settings

runner = CliRunner()


@pytest.fixture
def env(mini_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("ENGINE_DATA_DIR", str(mini_settings.data_dir))
    monkeypatch.setenv("ENGINE_REFERENCE_DIR", str(mini_settings.reference_dir))
    return mini_settings


def test_ingest_one_municipality(env: Settings) -> None:
    result = runner.invoke(app, ["ingest", "--muni", "28035"])

    assert result.exit_code == 0, result.output
    assert "manifest" in result.output
    assert (env.silver_dir / "parcels" / "cmun=28035" / "part-0.parquet").is_file()


def test_ingest_all_uses_every_municipality_with_cadastre(env: Settings) -> None:
    result = runner.invoke(app, ["ingest", "--all"])

    assert result.exit_code == 0, result.output
    assert (env.silver_dir / "parcels" / "cmun=28035" / "part-0.parquet").is_file()


def test_ingest_requires_a_selection(env: Settings) -> None:
    result = runner.invoke(app, ["ingest"])

    assert result.exit_code != 0
    # Rich styles the help on CI (GITHUB_ACTIONS forces a terminal); compare the plain text.
    assert "--muni" in click.unstyle(result.output)


def test_ingest_unknown_municipality_exits_with_error(env: Settings) -> None:
    result = runner.invoke(app, ["ingest", "--muni", "28999"])

    assert result.exit_code == 1
    assert "28999" in result.output


def test_tables_lists_row_counts(env: Settings) -> None:
    runner.invoke(app, ["ingest", "--muni", "28035"])

    result = runner.invoke(app, ["tables"])

    assert result.exit_code == 0, result.output
    assert "parcels" in result.output
    assert "cmun=28035" in result.output
    lines = [line for line in result.output.splitlines() if line.startswith("parcels ")]
    assert lines and lines[0].split()[-1] == "3"


def test_failed_checks_are_summarized(env: Settings) -> None:
    result = runner.invoke(app, ["ingest", "--muni", "28035"])

    assert "facility_municipalities" in result.output


def test_missing_data_folder_is_a_clean_error(env: Settings) -> None:
    (env.raw_dir / env.sources.cat_rustic).rmdir()

    result = runner.invoke(app, ["ingest", "--all"])

    assert result.exit_code == 1
    assert "CAT folder not found" in result.output
    assert "Traceback" not in result.output
