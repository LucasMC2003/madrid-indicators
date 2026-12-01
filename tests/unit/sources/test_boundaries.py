"""Administrative boundaries adapter (plan S4a).

Fixtures: Carabaña (035) and its neighbour Orusco de Tajuña (102), extracted from muni2024/secc2024.
"""

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import Polygon

from engine.io import validate
from engine.schemas import get_spec
from engine.sources.boundaries import BoundaryError, read_census_sections, read_municipalities

FIXTURES = Path(__file__).parents[2] / "fixtures" / "raw" / "boundaries"


def test_municipalities_use_five_digit_ine_codes() -> None:
    munis = read_municipalities(FIXTURES / "muni2024.shp")

    assert sorted(munis["cmun"]) == ["28035", "28102"]
    assert munis.set_index("cmun").loc["28035", "name"] == "Carabaña"
    validate(munis, get_spec("municipalities"))


def test_census_sections_build_ten_digit_ids() -> None:
    sections = read_census_sections(FIXTURES / "secc2024.shp")

    row = sections.set_index("section_id").loc["2803501001"]
    assert row["cmun"] == "28035"
    assert row["district_id"] == "2803501"
    validate(sections, get_spec("census_sections"))


def test_other_crs_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "muni_wgs84.shp"
    gpd.read_file(FIXTURES / "muni2024.shp").to_crs("EPSG:4326").to_file(path)

    with pytest.raises(BoundaryError, match="25830"):
        read_municipalities(path)


def test_invalid_geometries_are_repaired(tmp_path: Path) -> None:
    bowtie = Polygon([(480000, 4455000), (481000, 4456000), (481000, 4455000), (480000, 4456000)])
    path = tmp_path / "muni_bowtie.shp"
    gpd.GeoDataFrame(
        {"CMUN": ["035"], "CMUN4": ["0357"], "DESCR": ["Carabaña"], "ETIQUETA": ["Carabaña"]},
        geometry=[bowtie],
        crs="EPSG:25830",
    ).to_file(path, encoding="UTF-8")

    munis = read_municipalities(path)

    assert munis.geometry.is_valid.all()
    assert set(munis.geometry.geom_type) <= {"Polygon", "MultiPolygon"}
    assert munis.geometry.area.iloc[0] == pytest.approx(500_000)


@pytest.mark.data
def test_full_region_counts(raw_dir: Path) -> None:
    munis = read_municipalities(raw_dir / "muni2024" / "muni2024.shp")
    sections = read_census_sections(raw_dir / "secc2024" / "secc2024.shp")

    assert len(munis) == 179
    assert len(sections) == 4480
    validate(munis, get_spec("municipalities"))
    validate(sections, get_spec("census_sections"))
