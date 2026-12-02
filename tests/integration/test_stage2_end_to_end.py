"""Stage 1 + 2 end to end on real data (plan stage 2 S10).

Each test builds its own data dir whose ``raw/`` links to the real raw data (read-only), so the real
``silver/`` is never touched.

* Carabaña and El Álamo (no hospital within d0 = 3.6 km, so no neighbour demand): every model and
  evaluation, run twice → identical run ids and identical frames.
* The six thesis municipalities with the neighbours their indicator benchmark needs: opt-in
  (``ENGINE_E2E=1``), it ingests Madrid and takes minutes.
"""

import logging
import os
import time
from pathlib import Path

import pandas as pd
import pytest

from engine.config import Settings
from engine.evaluation.indicator_benchmark import DemandCoverageError
from engine.io import read_table
from engine.model_pipeline import FINE_DEFAULT, MODELS, run_evaluations, run_models
from engine.pipeline import run_ingest
from engine.schemas import get_spec

logger = logging.getLogger(__name__)

SMALL = ("28035", "28004")
THESIS = ("28035", "28004", "28007", "28006", "28058", "28074")
RUN_TABLES = ("population_nodes", "node_regions", "node_membership", "allocation_report")
AGGREGATED = ("kmeans", "schac2", "centroid", "weighted_centroid")


def isolated_settings(tmp_path: Path, raw_dir: Path) -> Settings:
    settings = Settings(data_dir=tmp_path / "data")
    settings.data_dir.mkdir(parents=True)
    (settings.data_dir / "raw").symlink_to(raw_dir.resolve(), target_is_directory=True)
    return settings


def snapshot(settings: Settings, cmun: str, runs: dict[str, str], evaluations: dict[str, str]) -> dict:
    frames = {}
    for model, run_id in runs.items():
        for table in RUN_TABLES:
            try:
                frames[(table, model)] = read_table(
                    get_spec(table), run_id=run_id, cmun=cmun, settings=settings
                )
            except FileNotFoundError:
                continue
    for evaluation, run_id in evaluations.items():
        frames[("evaluation_results", evaluation)] = read_table(
            get_spec("evaluation_results"), run_id=run_id, settings=settings
        )
    return frames


def assert_population_conserved(settings: Settings, cmun: str, runs: dict[str, str]) -> None:
    census = read_table(get_spec("section_population"), settings=settings)
    total = int(census.loc[census["section_id"].str[:5] == cmun, "population"].sum())
    fine = read_table(get_spec("population_nodes"), run_id=runs[FINE_DEFAULT], cmun=cmun, settings=settings)
    assert int(fine["population"].sum()) == total
    for model in AGGREGATED:
        nodes = read_table(get_spec("population_nodes"), run_id=runs[model], cmun=cmun, settings=settings)
        assert int(nodes["population"].sum()) == total, model


@pytest.mark.data
@pytest.mark.slow
def test_small_municipalities_end_to_end_are_deterministic(tmp_path: Path, raw_dir: Path) -> None:
    settings = isolated_settings(tmp_path, raw_dir)
    run_ingest(SMALL, settings=settings)
    for cmun in SMALL:
        runs = run_models(cmun, settings=settings)
        evaluations = run_evaluations(cmun, settings=settings)
        assert set(runs) == set(MODELS)
        assert_population_conserved(settings, cmun, runs)
        first = snapshot(settings, cmun, runs, evaluations)

        again = run_models(cmun, settings=settings)
        assert again == runs
        assert run_evaluations(cmun, settings=settings) == evaluations
        second = snapshot(settings, cmun, again, evaluations)
        assert first.keys() == second.keys()
        for key, frame in first.items():
            pd.testing.assert_frame_equal(frame, second[key], obj=str(key))

        benchmark = first[("evaluation_results", "model_benchmark")]
        assert set(benchmark["model_run_id"]) == set(runs.values())
        assert benchmark["value"].notna().all()


def _ensure_neighbours(settings: Settings, missing: list[str]) -> None:
    run_ingest(missing, settings=settings)
    for cmun in missing:
        run_models(cmun, [FINE_DEFAULT], settings=settings)


@pytest.mark.data
@pytest.mark.slow
@pytest.mark.skipif(os.environ.get("ENGINE_E2E") != "1", reason="set ENGINE_E2E=1 (ingests Madrid; minutes)")
def test_six_thesis_municipalities_with_neighbour_demand(tmp_path: Path, raw_dir: Path) -> None:
    settings = isolated_settings(tmp_path, raw_dir)
    started = time.perf_counter()
    run_ingest(THESIS, settings=settings)
    for cmun in THESIS:
        assert_population_conserved(settings, cmun, run_models(cmun, settings=settings))
    for cmun in THESIS:
        try:
            evaluations = run_evaluations(cmun, settings=settings)
        except DemandCoverageError as error:
            _ensure_neighbours(settings, list(error.missing))
            evaluations = run_evaluations(cmun, settings=settings)
        assert set(evaluations) == {"model_benchmark", "indicator_benchmark", "census_holdout"}
    logger.info("six municipalities end to end in %.0f s", time.perf_counter() - started)
