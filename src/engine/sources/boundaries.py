"""Administrative boundaries of the Community of Madrid (IECM, 2024 vintage).

``muni2024.shp``: ``CMUN`` is the 3-digit INE municipality code (``CMUN4`` adds the check digit).
``secc2024.shp``: ``CMUN`` + ``CDDISTRITO`` (2) + ``CDSECCION`` (3) form the INE section code.
Some source geometries are invalid; they are repaired here.
"""

from pathlib import Path

import geopandas as gpd

from engine.sources._geo import VectorSourceError, read_vector, valid_polygons

PROVINCE = "28"


class BoundaryError(VectorSourceError):
    """A boundary file does not have the expected structure."""


def read_municipalities(path: Path) -> gpd.GeoDataFrame:
    """``municipalities`` table: cmun, name, geometry."""
    raw = read_vector(path, error=BoundaryError)
    _require_columns(raw, {"CMUN", "DESCR"}, path)
    return gpd.GeoDataFrame(
        {"cmun": PROVINCE + raw["CMUN"].astype(str).str.zfill(3), "name": raw["DESCR"].astype(str)},
        geometry=valid_polygons(raw.geometry),
        crs=raw.crs,
    )


def read_census_sections(path: Path) -> gpd.GeoDataFrame:
    """``census_sections`` table: section_id, cmun, district_id, geometry."""
    raw = read_vector(path, error=BoundaryError)
    _require_columns(raw, {"CMUN", "CDDISTRITO", "CDSECCION"}, path)
    cmun = PROVINCE + raw["CMUN"].astype(str).str.zfill(3)
    district = cmun + raw["CDDISTRITO"].astype(str).str.zfill(2)
    return gpd.GeoDataFrame(
        {
            "section_id": district + raw["CDSECCION"].astype(str).str.zfill(3),
            "cmun": cmun,
            "district_id": district,
        },
        geometry=valid_polygons(raw.geometry),
        crs=raw.crs,
    )


def _require_columns(gdf: gpd.GeoDataFrame, columns: set[str], path: Path) -> None:
    missing = columns - set(gdf.columns)
    if missing:
        raise BoundaryError(f"{Path(path).name}: missing columns {sorted(missing)}")
