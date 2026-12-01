"""Pipeline registry, cross-table checks and manifest (plan S5a), on a miniature raw tree."""

import json
import shutil
from pathlib import Path

import pytest

from engine import manifest as manifest_module
from engine.config import Settings
from engine.io import read_table
from engine.pipeline import ASSETS, run_ingest
from engine.schemas import get_spec

FIXTURES = Path(__file__).parents[1] / "fixtures" / "raw"
REFERENCE = Path(__file__).parents[2] / "reference"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """A data dir whose raw/ mirrors the real layout, filled with the test fixtures."""
    settings = Settings(data_dir=tmp_path / "data", reference_dir=REFERENCE)
    layout, raw = settings.sources, tmp_path / "data" / "raw"

    cat_dir = raw / layout.cat_urban
    cat_dir.mkdir(parents=True)
    shutil.copy(FIXTURES / "28035U_sample.CAT", cat_dir / "28035U_17012025.CAT")
    (raw / layout.cat_rustic).mkdir()
    shutil.copytree(FIXTURES / "shp", raw / layout.parcels_shp)
    for target, source in [
        (layout.municipalities, "boundaries/muni2024"),
        (layout.census_sections, "boundaries/secc2024"),
        (layout.hospitals, "facilities/hospital"),
        (layout.health_centres, "facilities/centrosalud"),
        (layout.pharmacies, "facilities/farmacias"),
        (layout.public_schools, "facilities/educapu"),
        (layout.private_schools, "facilities/educapr"),
    ]:
        _copy_shapefile(FIXTURES / source, raw / target)
    shutil.copy(FIXTURES / "censo_2021_sample.csv", raw / layout.censo)
    (raw / layout.padron).parent.mkdir(parents=True)
    shutil.copy(FIXTURES / "padron_sample.csv", raw / layout.padron)
    return settings


def _copy_shapefile(stem: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    for part in stem.parent.glob(stem.name + ".*"):
        shutil.copy(part, target.with_suffix(part.suffix))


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
    assert manifest["reports"]["facilities"]["curated_rows_without_point"] == [
        "hospital:CH0052",
        "hospital:CH0080",
    ]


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
