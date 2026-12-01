"""Catastro vector cartography: urban parcels (``PARCELA``) and their census-section overlay.

Layout: ``28_UA_17012025_SHP/<DGC5>uA <code> <NAME>/<DGC5>uA_<code>_<date>_PARCELA.ZIP``. Folder
names and the DBF ``MUNICIPIO`` field use the Catastro (DGC) code, so the INE ``cmun`` is passed in by
the pipeline (see ``cadastre_cat.municipality_codes``). Only urban cartography (``uA``) is available,
so rustic CAT parcels have no geometry. DBF files have no ``.cpg``; they are ISO-8859-1.
"""

import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

from engine.config import TARGET_EPSG
from engine.sources._geo import DEFAULT_DBF_ENCODING, VectorSourceError, valid_polygons

MADRID_DELEGATION = 28
MIN_SHARE = 1e-6


class CadastreShpError(VectorSourceError):
    """Cadastral cartography is missing or inconsistent."""


def find_parcel_zip(shp_root: Path, dgc: str) -> Path:
    """Locate the PARCELA ZIP of a municipality by its DGC code."""
    folders = sorted(Path(shp_root).glob(f"{dgc}uA *"))
    if len(folders) != 1:
        raise CadastreShpError(f"expected one folder '{dgc}uA *' in {shp_root}, found {len(folders)}")
    zips = sorted(folders[0].glob("*_PARCELA.ZIP"))
    if len(zips) != 1:
        raise CadastreShpError(f"{folders[0].name}: expected one *_PARCELA.ZIP, found {len(zips)}")
    return zips[0]


def read_parcels(zip_path: Path, dgc: str, cmun: str) -> gpd.GeoDataFrame:
    """``parcels`` table: refcat, cmun, parcel_type, area_m2, geometry (one row per refcat)."""
    zip_path = Path(zip_path)
    raw = _read_zipped_shapefile(zip_path)
    _check_municipality(raw, dgc, zip_path)

    parcels = gpd.GeoDataFrame(
        {
            "refcat": raw["REFCAT"].astype(str).str.strip(),
            "cmun": cmun,
            "parcel_type": raw["TIPO"].astype(str).str.strip(),
            "area_m2": pd.to_numeric(raw["AREA"]).astype(float),
        },
        geometry=valid_polygons(raw.geometry),
        crs=raw.crs,
    )
    if parcels["refcat"].duplicated().any():
        parcels = parcels.dissolve(
            by="refcat", aggfunc={"cmun": "first", "parcel_type": "first", "area_m2": "sum"}
        ).reset_index()
    return parcels


def overlay_parcel_sections(parcels: gpd.GeoDataFrame, sections: gpd.GeoDataFrame) -> pd.DataFrame:
    """``parcel_sections``: area share of each parcel in each census section (sums to 1 per parcel).

    Shares are normalized over the part of the parcel covered by sections, so parcels that stick out
    of the 2024 section boundaries still allocate fully; parcels outside every section are dropped
    (the pipeline reports how many).
    """
    pieces = gpd.overlay(
        parcels[["refcat", "cmun", "geometry"]],
        sections[["section_id", "geometry"]],
        how="intersection",
        keep_geom_type=True,
    )
    pieces["area"] = pieces.geometry.area
    pieces = pieces[pieces["area"] > 0]
    pieces["overlap_share"] = pieces["area"] / pieces.groupby("refcat")["area"].transform("sum")
    pieces = pieces[pieces["overlap_share"] >= MIN_SHARE]
    pieces["overlap_share"] = pieces["overlap_share"] / pieces.groupby("refcat")["overlap_share"].transform(
        "sum"
    )
    return (
        pd.DataFrame(pieces[["refcat", "cmun", "section_id", "overlap_share"]])
        .sort_values(["refcat", "section_id"])
        .reset_index(drop=True)
    )


def _read_zipped_shapefile(zip_path: Path) -> gpd.GeoDataFrame:
    with zipfile.ZipFile(zip_path) as archive:
        shp_names = [n for n in archive.namelist() if n.upper().endswith(".SHP")]
    if len(shp_names) != 1:
        raise CadastreShpError(f"{zip_path.name}: expected one .SHP, found {shp_names}")
    raw = gpd.read_file(f"zip://{zip_path}!{shp_names[0]}", encoding=DEFAULT_DBF_ENCODING)
    epsg = raw.crs.to_epsg() if raw.crs is not None else None
    if epsg != TARGET_EPSG:
        raise CadastreShpError(f"{zip_path.name}: CRS is EPSG:{epsg}, expected EPSG:{TARGET_EPSG}")
    missing = {"REFCAT", "TIPO", "AREA", "DELEGACIO", "MUNICIPIO"} - set(raw.columns)
    if missing:
        raise CadastreShpError(f"{zip_path.name}: missing columns {sorted(missing)}")
    return raw


def _check_municipality(raw: gpd.GeoDataFrame, dgc: str, zip_path: Path) -> None:
    expected = (MADRID_DELEGATION, int(dgc[2:]))
    found = set(zip(raw["DELEGACIO"].astype(int), raw["MUNICIPIO"].astype(int), strict=True)) - {expected}
    if found:
        raise CadastreShpError(f"{zip_path.name}: parcels with DGC {sorted(found)}, expected {expected}")
