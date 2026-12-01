"""Centroid population models (thesis §2.1.1 and §2.1.2).

Both models create one node per census section. The node holds the whole population of the fine
nodes of its section, so population is conserved exactly. They differ only in the nucleus:

* ``GeometricCentroidModel`` (``centroid``): polygon centroid of the section (holes respected).
* ``WeightedCentroidModel`` (``weighted_centroid``): Σ p·x / Σ p of the fine nodes in the section.
  A section with zero population has no weights, so it falls back to the geometric centroid.

Regions are the section polygons clipped to the municipal boundary. The geometric centroid is taken
on the clipped polygon, so the nucleus belongs to the area the model actually covers.
"""

import logging
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import Point
from shapely.geometry.base import BaseGeometry

from engine.models.base import NODE_COLUMNS, ModelInputs, ModelOutput
from engine.spatial import coordinates, weighted_centroid

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GeometricCentroidParams:
    """The geometric centroid has no tunable parameters."""


@dataclass(frozen=True)
class WeightedCentroidParams:
    """The population-weighted centroid has no tunable parameters."""


def assign_sections(fine: gpd.GeoDataFrame, sections: gpd.GeoDataFrame) -> pd.Series:
    """Section id of every fine node, indexed like ``fine``.

    A valid ``section_id`` is kept. Otherwise the node takes the section that contains it (lowest id
    if it lies on a shared border), and a node outside every section takes the nearest one; the
    number of such nodes is logged.
    """
    section_ids = pd.Series(fine["section_id"].to_numpy(dtype=object), index=fine.index)
    unresolved = ~section_ids.isin(sections["section_id"])
    if not unresolved.any():
        return section_ids
    targets = sections[["section_id", "geometry"]].sort_values("section_id")
    pending = fine.loc[unresolved, ["geometry"]]
    contained = gpd.sjoin(pending, targets, how="inner", predicate="intersects")
    found = contained.groupby(level=0)["section_id"].min()
    section_ids.loc[found.index] = found
    lost = pending.index.difference(found.index)
    if len(lost):
        nearest = gpd.sjoin_nearest(fine.loc[lost, ["geometry"]], targets, how="left")
        section_ids.loc[lost] = nearest.groupby(level=0)["section_id"].min()
        logger.warning("%d fine nodes outside every section assigned to the nearest one", len(lost))
    return section_ids


def _polygonal(geometry: BaseGeometry) -> BaseGeometry:
    """Keep only the polygonal parts of a (possibly mixed) geometry."""
    parts = [g for g in shapely.get_parts(geometry) if g.geom_type in ("Polygon", "MultiPolygon")]
    return shapely.union_all(parts) if parts else shapely.Polygon()


def clipped_regions(sections: gpd.GeoDataFrame, boundary: BaseGeometry) -> gpd.GeoSeries:
    """Section polygons clipped to ``boundary``, indexed by section id and sorted by it.

    A section that does not meet the boundary keeps its own polygon (and a warning is logged).
    """
    ordered = sections.sort_values("section_id").set_index("section_id")
    clipped = [_polygonal(g.intersection(boundary)) for g in ordered.geometry]
    regions = []
    for section_id, original, clip in zip(ordered.index, ordered.geometry, clipped, strict=True):
        if clip.is_empty:
            logger.warning("section %s does not meet the municipal boundary; region not clipped", section_id)
        regions.append(original if clip.is_empty else clip)
    return gpd.GeoSeries(regions, index=ordered.index, crs=sections.crs)


class _CentroidModel:
    """Shared run logic; subclasses decide the nucleus of a section."""

    name: str

    def run(self, inputs: ModelInputs) -> ModelOutput:
        fine = inputs.fine_nodes
        regions = clipped_regions(inputs.sections, inputs.boundary)
        owner = assign_sections(fine, inputs.sections)
        population = fine["population"].groupby(owner).sum().reindex(regions.index, fill_value=0)
        nucleus = [self._nucleus(sid, regions[sid], fine, owner) for sid in regions.index]
        node_ids = [f"{self.name}-{sid}" for sid in regions.index]
        nodes = gpd.GeoDataFrame(
            {
                "node_id": node_ids,
                "section_id": regions.index.to_numpy(dtype=object),
                "land_use": None,
                "population": population.to_numpy(dtype=np.int64),
                "area_m2": regions.area.to_numpy(),
            },
            geometry=nucleus,
            crs=inputs.sections.crs,
        )[NODE_COLUMNS]
        region_frame = gpd.GeoDataFrame({"node_id": node_ids}, geometry=regions.to_numpy(), crs=regions.crs)
        membership = pd.DataFrame(
            {
                "fine_node_id": fine["node_id"].to_numpy(),
                "node_id": owner.map(lambda sid: f"{self.name}-{sid}").to_numpy(),
            }
        )
        return ModelOutput(nodes=nodes, regions=region_frame, membership=membership)

    def _nucleus(
        self, section_id: str, region: BaseGeometry, fine: gpd.GeoDataFrame, owner: pd.Series
    ) -> Point:
        return region.centroid


class GeometricCentroidModel(_CentroidModel):
    """One node per census section at the polygon centroid (thesis §2.1.1)."""

    name = "centroid"

    def __init__(self, params: GeometricCentroidParams | None = None) -> None:
        self.params = params or GeometricCentroidParams()


class WeightedCentroidModel(_CentroidModel):
    """One node per census section at the population-weighted mean of its fine nodes (§2.1.2).

    A section whose fine nodes hold no population (or that has none) uses its geometric centroid.
    """

    name = "weighted_centroid"

    def __init__(self, params: WeightedCentroidParams | None = None) -> None:
        self.params = params or WeightedCentroidParams()

    def _nucleus(
        self, section_id: str, region: BaseGeometry, fine: gpd.GeoDataFrame, owner: pd.Series
    ) -> Point:
        members = fine[owner.eq(section_id).to_numpy()]
        weights = members["population"].to_numpy(dtype=float)
        if weights.sum() <= 0:
            return region.centroid
        return Point(*weighted_centroid(coordinates(members), weights))
