"""Shared fixtures."""

import shutil
from pathlib import Path

import pytest

from engine.config import Settings


@pytest.fixture(scope="session")
def raw_dir() -> Path:
    """The real raw data directory; tests using it are skipped when it is missing."""
    path = Settings().raw_dir
    if not path.is_dir():
        pytest.skip(f"raw data not available at {path}")
    return path


FIXTURES = Path(__file__).parent / "fixtures" / "raw"
REFERENCE = Path(__file__).parents[1] / "reference"


@pytest.fixture
def mini_settings(tmp_path: Path) -> Settings:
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
    for target, source in [
        (layout.hospital_cnh, "facilities/CNH_sample.xlsx"),
        (layout.health_registry, "facilities/registry_sample.csv"),
    ]:
        (raw / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / source, raw / target)
    (raw / layout.padron).parent.mkdir(parents=True)
    shutil.copy(FIXTURES / "padron_sample.csv", raw / layout.padron)
    return settings


def _copy_shapefile(stem: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    for part in stem.parent.glob(stem.name + ".*"):
        shutil.copy(part, target.with_suffix(part.suffix))
