"""Shared helpers for vector sources: CRS assertion, encoding, geometry repair."""

from pathlib import Path

import geopandas as gpd
import shapely

from engine.config import TARGET_EPSG

DEFAULT_DBF_ENCODING = "ISO-8859-1"
_POLYGONAL = ("Polygon", "MultiPolygon")


class VectorSourceError(ValueError):
    """A vector source does not meet the expectations of the pipeline."""


def read_vector(path: Path, *, error: type[VectorSourceError] = VectorSourceError) -> gpd.GeoDataFrame:
    """Read a vector file asserting EPSG:25830; DBF encoding from ``.cpg`` (default ISO-8859-1)."""
    path = Path(path)
    cpg = path.with_suffix(".cpg")
    encoding = cpg.read_text().strip() if cpg.is_file() else DEFAULT_DBF_ENCODING
    gdf = gpd.read_file(path, encoding=encoding)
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
