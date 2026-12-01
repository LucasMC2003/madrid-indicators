"""Shared helpers for vector sources: CRS assertion, encoding, geometry repair."""

import logging
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely

from engine.config import TARGET_EPSG

DEFAULT_DBF_ENCODING = "ISO-8859-1"
_POLYGONAL = ("Polygon", "MultiPolygon")


logger = logging.getLogger(__name__)


class VectorSourceError(ValueError):
    """A vector source does not meet the expectations of the pipeline."""


def read_vector(path: Path, *, error: type[VectorSourceError] = VectorSourceError) -> gpd.GeoDataFrame:
    """Read a vector file asserting EPSG:25830.

    The DBF encoding comes from ``.cpg`` (default ISO-8859-1). Some Nomecalles layers declare UTF-8
    but mix in ISO-8859-1 rows; they are read as ISO-8859-1 and text columns are repaired.
    """
    path = Path(path)
    cpg = path.with_suffix(".cpg")
    encoding = cpg.read_text().strip() if cpg.is_file() else DEFAULT_DBF_ENCODING
    try:
        gdf = gpd.read_file(path, encoding=encoding)
    except UnicodeDecodeError:
        logger.warning(
            "%s: not valid %s, reading as %s and repairing text", path.name, encoding, DEFAULT_DBF_ENCODING
        )
        gdf = gpd.read_file(path, encoding=DEFAULT_DBF_ENCODING)
    text_columns = [c for c in gdf.columns if c != gdf.geometry.name and pd.api.types.is_string_dtype(gdf[c])]
    for column in text_columns:
        gdf[column] = repair_mojibake(gdf[column])
    epsg = gdf.crs.to_epsg() if gdf.crs is not None else None
    if epsg != TARGET_EPSG:
        raise error(f"{path.name}: CRS is EPSG:{epsg}, expected EPSG:{TARGET_EPSG}")
    return gdf


def valid_polygons(geometries: gpd.GeoSeries) -> gpd.GeoSeries:
    """Repair invalid geometries keeping only their polygonal parts (Polygon/MultiPolygon)."""
    repaired = geometries.make_valid()
    collections = repaired.geom_type == "GeometryCollection"
    if collections.any():
        polygonal = [
            shapely.union_all([g for g in shapely.get_parts(geom) if g.geom_type in _POLYGONAL])
            for geom in repaired[collections]
        ]
        repaired = repaired.copy()
        repaired[collections] = polygonal
    return repaired


def repair_mojibake(values: pd.Series) -> pd.Series:
    """Undo UTF-8 text that was decoded as ISO-8859-1 (``'El Ã\x81lamo'`` -> ``'El Álamo'``).

    Values that are not mojibake (already correct, or with characters outside ISO-8859-1) are kept.
    """

    def fix(value: object) -> object:
        if not isinstance(value, str):
            return value
        try:
            return value.encode("iso-8859-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return value

    return values.map(fix)
