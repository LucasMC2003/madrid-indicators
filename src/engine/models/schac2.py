"""SCHAC2: spatially constrained hierarchical clustering of the dasymetric nodes (thesis §4.3.4).

Phase 1 pre-clusters populated cells around high-priority seeds (``_schac2_precluster``); phases 2-3
merge neighbouring pre-clusters by a heuristic quality until the target count or early termination
(``_schac2_merge``). The output node of a cluster is its population-weighted centroid (*nucleus*).

Region choice: the region of a node is the union of the 100 m square cells of its populated members
(the geometry SCHAC2 itself merges), clipped to the municipal boundary. It is valid and inside the
boundary but, since neighbouring cells overlap, regions of adjacent clusters may overlap slightly.
Zero-population fine nodes are not clustered (legacy behaviour); for ``membership`` each one joins
the cluster of its nearest populated fine node.
"""

import logging
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry

from engine.models._schac2_merge import (
    MergeConfig,
    hierarchical_merge,
    restrict_neighbours,
    target_clusters,
)
from engine.models._schac2_precluster import Cluster, PreclusterConfig, initial_cells, precluster
from engine.models.base import NODE_COLUMNS, ModelInputs, ModelOutput
from engine.spatial import coordinates, knn

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SCHAC2Params:
    """Legacy ``SCHAC2Config`` (export options dropped). Defaults are the legacy defaults.

    ``top_n_priority_nodes``, ``max_preclusters_per_landuse``, ``min_population_threshold`` and
    ``random_state`` are accepted for fidelity but have no effect in the legacy algorithm either.
    """

    top_n_priority_nodes: int = 50
    population_threshold_pct: float = 0.05
    max_preclusters_per_landuse: int = 10
    min_clusters: int = 3
    max_clusters: int = 30
    target_reduction_ratio: float | None = None
    max_search_distance: float = 200.0
    population_weight: float = 0.3
    early_termination_threshold: float = 0.01
    min_population_threshold: float = 1.0
    land_use_constraint: bool = True
    contiguity_requirement: bool = True
    random_state: int | None = 42
    # Author decision 2026-12-02: legacy merge-phase filter, configurable. None = max_search_distance
    # (legacy behaviour, default); inf = pure contiguity (thesis text).
    merge_max_distance: float | None = None


class SCHAC2Model:
    """SCHAC2 as a ``PopulationModel``; deterministic (no randomness is involved)."""

    name = "schac2"

    def __init__(self, params: SCHAC2Params | None = None) -> None:
        self.params = params or SCHAC2Params()

    def run(self, inputs: ModelInputs) -> ModelOutput:
        """Cluster the fine nodes of one municipality into SCHAC2 nodes, regions and membership."""
        fine = inputs.fine_nodes.reset_index(drop=True)
        clusters = self.cluster(fine)
        node_ids = [f"schac2-{i + 1}" for i in range(len(clusters))]
        regions = _regions(clusters, node_ids, inputs.boundary, fine.crs)
        nodes = _nodes(clusters, node_ids, regions, inputs.sections, fine.crs)
        membership = _membership(fine, clusters, node_ids)
        return ModelOutput(nodes=nodes, regions=regions, membership=membership)

    def cluster(self, fine: gpd.GeoDataFrame) -> list[Cluster]:
        """Phases 1-3 on fine nodes with a positional index; returns the final clusters."""
        p = self.params
        populated = np.flatnonzero(fine["population"].to_numpy() > 0)
        if len(populated) == 0:
            raise ValueError("SCHAC2 needs at least one populated fine node")
        cells = initial_cells(
            populated,
            coordinates(fine)[populated],
            fine["population"].to_numpy()[populated],
            fine["land_use"].astype(str).to_numpy()[populated],
        )
        config = PreclusterConfig(
            population_threshold_pct=p.population_threshold_pct,
            max_merge_distance=p.max_search_distance,
            contiguity_requirement=p.contiguity_requirement,
            same_landuse_only=p.land_use_constraint,
        )
        merge_distance = p.max_search_distance if p.merge_max_distance is None else p.merge_max_distance
        preclusters = restrict_neighbours(precluster(cells, config), merge_distance)
        target = target_clusters(len(preclusters), p.min_clusters, p.max_clusters, p.target_reduction_ratio)
        logger.info("SCHAC2: %d cells → %d pre-clusters, target %d", len(cells), len(preclusters), target)
        merge = MergeConfig(target, p.population_weight, p.early_termination_threshold)
        return hierarchical_merge(preclusters, merge)


def _polygonal(geometry: BaseGeometry) -> Polygon | MultiPolygon:
    """Polygonal part of a (possibly mixed) geometry; raises when there is none."""
    parts = [
        g
        for g in shapely.get_parts(shapely.make_valid(geometry))
        if g.geom_type == "Polygon" and not g.is_empty
    ]
    if not parts:
        raise ValueError("SCHAC2 cluster region does not intersect the municipal boundary")
    return parts[0] if len(parts) == 1 else MultiPolygon(parts)


def _regions(clusters: list[Cluster], node_ids: list[str], boundary: BaseGeometry, crs) -> gpd.GeoDataFrame:  # noqa: ANN001
    """Union of member cells clipped to the boundary, one row per node."""
    geometries = [_polygonal(c.geometry.intersection(boundary)) for c in clusters]
    return gpd.GeoDataFrame({"node_id": node_ids}, geometry=geometries, crs=crs)


def _nodes(
    clusters: list[Cluster],
    node_ids: list[str],
    regions: gpd.GeoDataFrame,
    sections: gpd.GeoDataFrame,
    crs,  # noqa: ANN001
) -> gpd.GeoDataFrame:
    """Nodes table: nucleus = population-weighted centroid, section containing the nucleus."""
    points = [Point(c.centroid) for c in clusters]
    nodes = gpd.GeoDataFrame(
        {
            "node_id": node_ids,
            "section_id": _sections_of(points, sections),
            "land_use": [c.land_use for c in clusters],
            "population": np.array([c.population for c in clusters], dtype="int64"),
            "area_m2": regions.geometry.area.to_numpy(),
        },
        geometry=points,
        crs=crs,
    )
    return nodes[NODE_COLUMNS]


def _sections_of(points: list[Point], sections: gpd.GeoDataFrame) -> list[str | None]:
    """Census section containing each point (first match), ``None`` outside every section."""
    found: list[str | None] = [None] * len(points)
    if len(sections) == 0:
        return found
    point_ix, section_ix = sections.sindex.query(points, predicate="intersects")
    section_ids = sections["section_id"].to_numpy()
    for p, s in zip(point_ix[::-1], section_ix[::-1], strict=True):
        found[int(p)] = str(section_ids[s])
    return found


def _membership(fine: gpd.GeoDataFrame, clusters: list[Cluster], node_ids: list[str]) -> pd.DataFrame:
    """Every fine node → node id; zero-population nodes join their nearest populated node."""
    owner = np.full(len(fine), -1)
    for k, cluster in enumerate(clusters):
        owner[list(cluster.cells)] = k
    orphans = np.flatnonzero(owner < 0)
    if len(orphans):
        clustered = np.flatnonzero(owner >= 0)
        xy = coordinates(fine)
        _, nearest = knn(xy[orphans], xy[clustered], k=1)
        owner[orphans] = owner[clustered[nearest[:, 0]]]
    return pd.DataFrame(
        {"fine_node_id": fine["node_id"].astype(str).to_numpy(), "node_id": np.asarray(node_ids)[owner]}
    )
