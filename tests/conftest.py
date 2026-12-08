"""Shared fixtures."""

import shutil
from pathlib import Path

import pytest

from engine.config import Settings
from engine.models.base import ModelInputs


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
        (layout.zbs, "zbs/zonas_basicas_salud"),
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


# --- stage 2 shared fixtures (S0): every model step uses these, none redefines them ---------------

# Catastro-derived Carabaña fixtures (parcel-level nodes and golden masters) are not published: the
# Catastro licence forbids disseminating parcel-level data (docs/LICENSING.md). They live outside the
# repository in <data>/fixtures-private/carabana; tests that need them are skipped when it is missing.
CARABANA = Settings().data_dir / "fixtures-private" / "carabana"


def legacy_dasymetric_inputs() -> ModelInputs:
    """Carabaña ``ModelInputs`` built from the legacy dasymetric CSV that the golden masters use.

    Columns map as: ``node_id`` → node_id, ``population``, ``terrain`` → land_use,
    ``area_km2`` × 1e6 → area_m2, (``nucleus_x``, ``nucleus_y``) → Point geometry. Carabaña has a single
    census section (2803501001). Row order is the CSV order (legacy algorithms depend on it).
    """
    import geopandas as gpd
    import pandas as pd

    from engine.sources.boundaries import read_census_sections, read_municipalities

    raw = pd.read_csv(CARABANA / "dasymetric_nodes.csv")
    fine = gpd.GeoDataFrame(
        {
            "node_id": raw["node_id"].astype(str),
            "section_id": "2803501001",
            "land_use": raw["terrain"].astype(str),
            "population": raw["population"].astype(int),
            "area_m2": raw["area_km2"].astype(float) * 1e6,
        },
        geometry=gpd.points_from_xy(raw["nucleus_x"], raw["nucleus_y"]),
        crs="EPSG:25830",
    )
    munis = read_municipalities(FIXTURES / "boundaries" / "muni2024.shp")
    sections = read_census_sections(FIXTURES / "boundaries" / "secc2024.shp")
    return ModelInputs(
        cmun="28035",
        fine_nodes=fine,
        sections=sections[sections["cmun"] == "28035"].reset_index(drop=True),
        boundary=munis.loc[munis["cmun"] == "28035", "geometry"].iloc[0],
    )


@pytest.fixture(scope="session")
def carabana_inputs():
    """Real Carabaña fine nodes (legacy dasymetric output, 1,508 nodes, 1,615 people); private fixture."""
    if not CARABANA.is_dir():
        pytest.skip(f"private Carabaña fixtures not available at {CARABANA}")
    return legacy_dasymetric_inputs()


@pytest.fixture
def synthetic_inputs():
    """Tiny deterministic case: two dense blobs (V) and a sparse industrial strip (I) in a 1 km square."""
    import geopandas as gpd
    import numpy as np
    from shapely.geometry import box

    rng = np.random.default_rng(7)
    blob_a = rng.normal([200, 200], 30, size=(20, 2))
    blob_b = rng.normal([800, 700], 30, size=(20, 2))
    strip = np.column_stack([np.linspace(100, 900, 10), np.full(10, 950.0)])
    xy = np.vstack([blob_a, blob_b, strip])
    fine = gpd.GeoDataFrame(
        {
            "node_id": [f"p{i:03d}" for i in range(len(xy))],
            "section_id": "2803501001",
            "land_use": ["V"] * 40 + ["I"] * 10,
            "population": [5] * 40 + [0] * 10,
            "area_m2": 400.0,
        },
        geometry=gpd.points_from_xy(xy[:, 0], xy[:, 1]),
        crs="EPSG:25830",
    )
    boundary = box(0, 0, 1000, 1000)
    sections = gpd.GeoDataFrame(
        {"section_id": ["2803501001"], "cmun": ["28035"], "district_id": ["2803501"]},
        geometry=[boundary],
        crs="EPSG:25830",
    )
    return ModelInputs(cmun="28035", fine_nodes=fine, sections=sections, boundary=boundary)


@pytest.fixture
def masked_grid():
    """100 m grid over a 1 km × 0.8 km rectangle with the north-east corner masked out."""
    from shapely.geometry import Polygon

    from engine.evaluation.surfaces import make_grid

    return make_grid(Polygon([(0, 0), (1000, 0), (1000, 400), (600, 800), (0, 800)]), cell_m=100)
