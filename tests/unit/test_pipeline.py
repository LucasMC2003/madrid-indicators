"""Pipeline registry, cross-table checks and manifest (plan S5a), on a miniature raw tree."""

import json
from pathlib import Path

import pytest

from engine import manifest as manifest_module
from engine import pipeline
from engine.config import DataDirError, Settings
from engine.io import read_table
from engine.pipeline import ASSETS, run_ingest
from engine.schemas import get_spec


@pytest.fixture
def settings(mini_settings: Settings) -> Settings:
    return mini_settings


def test_assets_are_declared_in_dependency_order() -> None:
    seen: set[str] = set()
    for asset in ASSETS:
        assert set(asset.depends_on) <= seen, asset.name
        seen.add(asset.name)


def test_ingest_writes_every_table(settings: Settings) -> None:
    run_ingest(["28035"], settings=settings)

    assert len(read_table(get_spec("municipalities"), settings=settings)) == 2
    assert len(read_table(get_spec("parcels"), cmun="28035", settings=settings)) == 3
    attrs = read_table(get_spec("parcel_attributes"), cmun="28035", settings=settings)
    assert attrs.set_index("refcat").loc["9000001XX0000A", "dwellings"] == 3
    shares = read_table(get_spec("parcel_sections"), cmun="28035", settings=settings)
    assert set(shares["section_id"]) == {"2803501001"}


def test_manifest_records_sources_tables_and_checks(settings: Settings) -> None:
    manifest_path = run_ingest(["28035"], settings=settings)

    manifest = json.loads(manifest_path.read_text())
    sources = {s["path"]: s for s in manifest["sources"]}
    assert "28_U_17012025_CAT_descomprimidos/28035U_17012025.CAT" in sources
    assert len(sources["Censo_2021.csv"]["sha256"]) == 64
    tables = {(t["table"], t["cmun"]): t for t in manifest["tables"]}
    assert tables[("parcels", "28035")]["rows"] == 3
    assert tables[("parcels", "28035")]["schema_version"] == 1
    checks = {c["name"]: c for c in manifest["checks"]}
    assert checks["refcat_match:28035"]["metrics"]["shp_parcels_in_cat"] == 1.0
    assert checks["cat_point_in_parcel:28035"]["metrics"]["share"] == 1.0
    assert checks["dwellings_with_geometry:28035"]["metrics"]["share"] == 1.0
    assert checks["section_vintage"]["ok"] is True
    assert manifest["reports"]["facilities"]["hospitals_without_capacity"] == ["hospital:CH0060"]
    assert "hospital_capacity/cnh_2025/CNH_2025.xlsx" in sources


def test_facilities_outside_known_municipalities_are_reported(settings: Settings) -> None:
    manifest = json.loads(run_ingest(["28035"], settings=settings).read_text())

    check = {c["name"]: c for c in manifest["checks"]}["facility_municipalities"]
    assert check["ok"] is False
    assert "28058" in check["metrics"]["unknown_cmuns"]


def test_ingest_is_idempotent(settings: Settings) -> None:
    run_ingest(["28035"], settings=settings)
    first = read_table(get_spec("cadastral_units"), cmun="28035", settings=settings)

    run_ingest(["28035"], settings=settings)

    assert read_table(get_spec("cadastral_units"), cmun="28035", settings=settings).equals(first)


def test_source_hashes_are_cached_by_size_and_mtime(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    hashed: list[Path] = []
    real_sha256 = manifest_module._sha256
    monkeypatch.setattr(manifest_module, "_sha256", lambda path: hashed.append(path) or real_sha256(path))

    run_ingest(["28035"], settings=settings)
    first_run = len(hashed)
    run_ingest(["28035"], settings=settings)

    assert first_run > 0
    assert len(hashed) == first_run


def test_unknown_municipality_fails_before_writing(settings: Settings) -> None:
    with pytest.raises(KeyError, match="28999"):
        run_ingest(["28999"], settings=settings)

    assert not settings.silver_dir.exists()


# --- review fixes (S6) -------------------------------------------------------------------------


def test_failed_run_still_writes_a_manifest_marked_failed(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(ctx, cmun):
        raise RuntimeError("boom")

    assets = tuple(a if a.name != "parcels" else pipeline.Asset("parcels", "cmun", broken) for a in ASSETS)
    monkeypatch.setattr(pipeline, "ASSETS", assets)

    with pytest.raises(RuntimeError, match="boom"):
        run_ingest(["28035"], settings=settings)

    [path] = settings.manifest_dir.glob("2*.json")
    manifest = json.loads(path.read_text())
    assert manifest["status"] == "failed"
    assert "boom" in manifest["error"]
    assert ("cadastral_units", "28035") in {(t["table"], t["cmun"]) for t in manifest["tables"]}


def test_successful_run_is_marked_complete(settings: Settings) -> None:
    manifest = json.loads(run_ingest(["28035"], settings=settings).read_text())

    assert manifest["status"] == "complete"


def test_municipal_frames_are_released_after_each_municipality(settings: Settings) -> None:
    ctx = pipeline.Context(settings=settings, manifest=pipeline.Manifest(settings=settings, cmuns=["28035"]))
    for asset in ASSETS:
        if asset.partitioning == "region":
            pipeline._materialize(ctx, asset, None)

    results = pipeline._ingest_municipality(ctx, "28035")

    assert {r.name for r in results} >= {"refcat_match:28035", "parcel_section_coverage:28035"}
    assert not [key for key in ctx.built if key[1] == "28035"]


def test_missing_cat_folder_is_an_actionable_error(settings: Settings) -> None:
    (settings.raw_dir / settings.sources.cat_rustic).rmdir()

    with pytest.raises(DataDirError, match="28_R_17012025_CAT"):
        run_ingest(["28035"], settings=settings)


def test_corrupt_hash_cache_is_ignored(settings: Settings) -> None:
    settings.manifest_dir.mkdir(parents=True)
    (settings.manifest_dir / "hash_cache.json").write_text("{not json")

    manifest = json.loads(run_ingest(["28035"], settings=settings).read_text())

    assert manifest["status"] == "complete"
