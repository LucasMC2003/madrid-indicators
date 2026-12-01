"""End-to-end stage 1 ingest on real data (plan S6). Skipped when raw data is missing.

Carabaña (28035): rural, one census section. El Álamo (28004): four sections (review finding H2).
"""

import json
import time
from pathlib import Path

import pytest

from engine.config import Settings
from engine.io import read_table
from engine.pipeline import run_ingest
from engine.schemas import get_spec

pytestmark = pytest.mark.data
MUNICIPALITIES = ["28035", "28004"]
MAX_SECONDS = 120


@pytest.fixture(scope="module")
def run(raw_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> tuple[Settings, dict, float]:
    data_dir = tmp_path_factory.mktemp("data")
    (data_dir / "raw").symlink_to(raw_dir, target_is_directory=True)
    settings = Settings(data_dir=data_dir)
    start = time.perf_counter()
    manifest = json.loads(run_ingest(MUNICIPALITIES, settings=settings).read_text())
    return settings, manifest, time.perf_counter() - start


def checks(manifest: dict) -> dict[str, dict]:
    return {c["name"]: c for c in manifest["checks"]}


def test_runs_within_time_budget(run) -> None:
    _, _, seconds = run

    assert seconds < MAX_SECONDS


def test_every_table_is_written_for_both_municipalities(run) -> None:
    _, manifest, _ = run
    written = {(t["table"], t["cmun"]) for t in manifest["tables"]}

    for table in ["cadastral_parcels", "cadastral_units", "parcel_attributes", "parcels", "parcel_sections"]:
        for cmun in MUNICIPALITIES:
            assert (table, cmun) in written


@pytest.mark.parametrize("cmun", MUNICIPALITIES)
def test_cartography_and_cat_join(run, cmun: str) -> None:
    _, manifest, _ = run
    results = checks(manifest)

    assert results[f"refcat_match:{cmun}"]["metrics"]["shp_parcels_in_cat"] >= 0.95
    assert results[f"cat_point_in_parcel:{cmun}"]["metrics"]["share"] >= 0.95
    assert results[f"parcel_section_coverage:{cmun}"]["ok"]


def test_el_alamo_parcels_cover_its_four_sections(run) -> None:
    settings, _, _ = run

    shares = read_table(get_spec("parcel_sections"), cmun="28004", settings=settings)

    assert shares["section_id"].nunique() == 4
    assert shares.groupby("refcat")["overlap_share"].sum().between(1 - 1e-6, 1 + 1e-6).all()


def test_census_sections_of_test_municipalities_have_geometry(run) -> None:
    _, manifest, _ = run

    assert checks(manifest)["section_vintage"]["ok"]


def test_section_gaps_are_multiples_of_three(run) -> None:
    settings, _, _ = run

    population = read_table(get_spec("municipal_population"), settings=settings)
    censo = population[(population["source"] == "censo") & population["cmun"].isin(MUNICIPALITIES)]

    assert (censo["section_gap"] % 3 == 0).all()


def test_all_spatial_tables_are_in_etrs89_utm30(run) -> None:
    settings, _, _ = run

    for name in ["parcels", "municipalities", "census_sections", "facilities"]:
        spec = get_spec(name)
        cmun = "28035" if spec.partitioning == "cmun" else None
        assert read_table(spec, cmun=cmun, settings=settings).crs.to_epsg() == 25830
