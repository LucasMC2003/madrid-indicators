"""Voronoi regions of point sites clipped to a boundary (thesis §2.2.2 K-means regions)."""

import logging

import numpy as np
from shapely import MultiPoint, Point
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import voronoi_diagram
from shapely.strtree import STRtree

logger = logging.getLogger(__name__)

EMPTY_REGION = Polygon()


def voronoi_regions(sites: np.ndarray, boundary: BaseGeometry) -> list[BaseGeometry]:
    """Voronoi cell of every site, intersected with ``boundary``, in the order of ``sites``.

    A single site owns the whole boundary. A site whose cell does not meet the boundary gets an
    empty polygon (area 0) instead of a made-up buffer, so region areas always add up to at most the
    boundary area.

    Args:
        sites: (n, 2) array of distinct site coordinates.
        boundary: Polygonal clipping geometry.

    Returns:
        One geometry per site (Polygon or MultiPolygon).
    """
    if len(sites) == 0:
        return []
    if len(sites) == 1:
        return [boundary]
    points = [Point(x, y) for x, y in sites]
    cells = list(voronoi_diagram(MultiPoint(points), envelope=boundary).geoms)
    tree = STRtree(cells)
    regions: list[BaseGeometry] = []
    for point in points:
        owner = _owning_cell(point, cells, tree)
        regions.append(EMPTY_REGION if owner is None else owner.intersection(boundary))
    return regions


def _owning_cell(point: Point, cells: list[BaseGeometry], tree: STRtree) -> BaseGeometry | None:
    """The Voronoi cell that contains ``point`` (the nearest one when the point sits on an edge)."""
    hits = tree.query(point, predicate="intersects")
    if len(hits) == 0:
        logger.warning("site %s matches no Voronoi cell", point.wkt)
        return None
    best = min(hits, key=lambda i: (cells[i].distance(point), i))
    return cells[best]
