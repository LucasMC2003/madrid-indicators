"""Cadastral cartography (PARCELA) and parcel ↔ census section overlay (plan S4d).

Fixture: three synthetic parcels in Carabaña (squares) whose CAT land areas are 4,097, 57 and 54 m².
"""

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box

from engine.io import validate
from engine.schemas import get_spec
from engine.sources.cadastre_shp import (
    CadastreShpError,
    find_parcel_zip,
    overlay_parcel_sections,
    read_parcels,
)

SHP_ROOT = Path(__file__).parents[2] / "fixtures" / "raw" / "shp"


def test_parcel_zip_is_found_by_dgc_code() -> None:
    path = find_parcel_zip(SHP_ROOT, dgc="28035")

    assert path.name == "28035uA_28309_18012025_PARCELA.ZIP"


def test_missing_municipality_folder_is_reported() -> None:
    with pytest.raises(CadastreShpError, match="28900"):
        find_parcel_zip(SHP_ROOT, dgc="28900")


def test_parcels_match_cat_land_areas() -> None:
    parcels = read_parcels(find_parcel_zip(SHP_ROOT, dgc="28035"), dgc="28035", cmun="28035")

    areas = parcels.set_index("refcat")["area_m2"].to_dict()
    assert areas == {"9000001XX0000A": 4097, "9000002XX0000B": 57, "9000003XX0000C": 54}
    assert set(parcels["parcel_type"]) == {"U"}
    validate(parcels, get_spec("parcels"), cmun="28035")


def test_parcels_from_another_dgc_are_rejected() -> None:
    with pytest.raises(CadastreShpError, match="DGC"):
        read_parcels(find_parcel_zip(SHP_ROOT, dgc="28035"), dgc="28036", cmun="28036")


def _sections() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"section_id": ["2803501001", "2803501002"], "cmun": "28035", "district_id": "2803501"},
        geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10)],
        crs="EPSG:25830",
    )


def _parcels(geometries: dict[str, object]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"refcat": list(geometries), "cmun": "28035"}, geometry=list(geometries.values()), crs="EPSG:25830"
    )


def test_overlay_splits_parcel_by_area_share() -> None:
    parcels = _parcels({"AAAAAAAAAAAAAA": box(7, 0, 17, 10)})

    shares = overlay_parcel_sections(parcels, _sections())

    by_section = shares.set_index("section_id")["overlap_share"].to_dict()
    assert by_section == pytest.approx({"2803501001": 0.3, "2803501002": 0.7})
    validate(shares, get_spec("parcel_sections"), cmun="28035")


def test_overlay_normalizes_parcels_partly_outside_all_sections() -> None:
    parcels = _parcels({"BBBBBBBBBBBBBB": box(15, 0, 25, 10)})

    shares = overlay_parcel_sections(parcels, _sections())

    assert shares["overlap_share"].sum() == pytest.approx(1.0)
    assert shares["section_id"].tolist() == ["2803501002"]


def test_overlay_drops_parcels_outside_every_section() -> None:
    parcels = _parcels({"CCCCCCCCCCCCCC": box(30, 30, 40, 40), "AAAAAAAAAAAAAA": box(1, 1, 2, 2)})

    shares = overlay_parcel_sections(parcels, _sections())

    assert shares["refcat"].tolist() == ["AAAAAAAAAAAAAA"]
