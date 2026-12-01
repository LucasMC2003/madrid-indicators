"""SCHAC2 phase 1: population-guided pre-clustering (thesis §4.3.4).

Port of ``legacy/src/data_processing/models/schac2/population_guided_init.py``. Every populated fine
node becomes a 100 m square *cell* centred on its nucleus (the legacy assumption); seeds are taken in
decreasing priority and greedily absorb contiguous same-land-use cells until the population threshold.

Neighbour sets are plain ``set[int]`` built by ascending insertion, exactly like the legacy, because
the greedy growth breaks priority ties by set iteration order. After growth, pre-cluster neighbours
are the cell graph contracted onto pre-cluster ids (the legacy kept ids of absorbed cells).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

CELL_SIZE_M = 100.0
CELL_AREA_KM2 = CELL_SIZE_M * CELL_SIZE_M / 1_000_000
PRIORITY_POPULATION_WEIGHT = 0.7
PRIORITY_DENSITY_WEIGHT = 0.3


@dataclass(frozen=True)
class Cluster:
    """A (pre-)cluster of populated cells. ``node_id`` is the smallest member cell id."""

    node_id: int
    centroid: tuple[float, float]
    geometry: BaseGeometry
    population: int
    area_km2: float
    land_use: str
    cells: tuple[int, ...]
    neighbors: set[int]
    priority: float


@dataclass(frozen=True)
class PreclusterConfig:
    """Phase 1 parameters (legacy ``PreClusteringConfig``)."""

    population_threshold_pct: float
    max_merge_distance: float
    contiguity_requirement: bool
    same_landuse_only: bool


def cell_square(x: float, y: float) -> BaseGeometry:
    """The legacy 100 m square cell centred on a nucleus."""
    half = CELL_SIZE_M / 2
    return box(x - half, y - half, x + half, y + half)


def _min_max(values: np.ndarray) -> np.ndarray:
    """Values rescaled to [0, 1]; all zeros when they are all equal."""
    span = float(values.max() - values.min()) if len(values) else 0.0
    return (values - values.min()) / span if span > 0 else np.zeros(len(values))


def priority_scores(population: np.ndarray, area_km2: np.ndarray | float) -> np.ndarray:
    """Thesis priority ``0.7·P_norm + 0.3·Density_norm`` with both min-max normalized to [0, 1].

    The legacy mixed raw population with density in people/km² (density dominated).
    """
    population = np.asarray(population, dtype=float)
    area = np.broadcast_to(np.asarray(area_km2, dtype=float), population.shape)
    density = np.divide(population, area, out=np.zeros_like(population), where=area > 0)
    return PRIORITY_POPULATION_WEIGHT * _min_max(population) + PRIORITY_DENSITY_WEIGHT * _min_max(density)


def initial_cells(
    ids: Sequence[int], xy: np.ndarray, population: np.ndarray, land_use: Sequence[str]
) -> list[Cluster]:
    """One single-cell cluster per populated fine node (legacy ``_create_initial_nodes``)."""
    scores = priority_scores(population.astype(float), CELL_AREA_KM2)
    return [
        Cluster(
            node_id=int(ids[k]),
            centroid=(float(xy[k, 0]), float(xy[k, 1])),
            geometry=cell_square(float(xy[k, 0]), float(xy[k, 1])),
            population=int(population[k]),
            area_km2=CELL_AREA_KM2,
            land_use=str(land_use[k]),
            cells=(int(ids[k]),),
            neighbors=set(),
            priority=float(scores[k]),
        )
        for k in range(len(ids))
    ]


def cell_graph(cells: list[Cluster], max_distance: float, contiguity: bool) -> dict[int, set[int]]:
    """Neighbourhood via ``shapely.STRtree``: centres within ``max_distance`` and, if required,
    intersecting cells. Same graph as the legacy O(n²) loop; each set is filled in ascending order."""
    graph: dict[int, set[int]] = {c.node_id: set() for c in cells}
    if not cells:
        return graph
    xy = np.array([c.centroid for c in cells], dtype=float)
    if contiguity:
        squares = np.array([c.geometry for c in cells])
        left, right = STRtree(squares).query(squares, predicate="intersects")
    else:
        points = shapely.points(xy)
        left, right = STRtree(points).query(points, predicate="dwithin", distance=max_distance)
    distances = np.sqrt((xy[left, 0] - xy[right, 0]) ** 2 + (xy[left, 1] - xy[right, 1]) ** 2)
    keep = (left != right) & (distances <= max_distance)
    for a, b in sorted(zip(left[keep].tolist(), right[keep].tolist(), strict=True)):
        graph[cells[a].node_id].add(cells[b].node_id)
    return graph


def contract_graph(graph: dict[int, set[int]], clusters: list[Cluster]) -> list[Cluster]:
    """Clusters whose neighbours are the ids of the clusters owning a neighbouring cell."""
    owner = {cell: c.node_id for c in clusters for cell in c.cells}
    result = []
    for cluster in clusters:
        neighbours = {owner[n] for cell in cluster.cells for n in graph[cell]} - {cluster.node_id}
        result.append(replace(cluster, neighbors=neighbours))
    return result


def precluster(cells: list[Cluster], config: PreclusterConfig) -> list[Cluster]:
    """Phase 1: greedy growth of seeds in decreasing priority (legacy ``_perform_preclustering``)."""
    graph = cell_graph(cells, config.max_merge_distance, config.contiguity_requirement)
    by_id = {c.node_id: replace(c, neighbors=graph[c.node_id]) for c in cells}
    threshold = sum(c.population for c in cells) * config.population_threshold_pct
    merged: set[int] = set()
    result = []
    for seed in sorted(by_id.values(), key=lambda c: c.priority, reverse=True):
        if seed.node_id in merged:
            continue
        members = _grow(seed, by_id, merged, threshold, config.same_landuse_only)
        merged.add(seed.node_id)
        result.append(merge_preclusters([by_id[i] for i in members]))
    return contract_graph(graph, result)


def _grow(
    seed: Cluster, by_id: dict[int, Cluster], merged: set[int], threshold: float, same_landuse: bool
) -> list[int]:
    """Member ids of the pre-cluster grown from ``seed`` (mutates ``merged`` like the legacy)."""
    members, population, member_ids = [seed.node_id], seed.population, {seed.node_id}
    candidates = list(seed.neighbors - merged)
    while candidates and population < threshold:
        best, best_score = None, -1.0
        for candidate_id in candidates:
            if candidate_id in merged:
                continue
            candidate = by_id[candidate_id]
            if same_landuse and candidate.land_use != seed.land_use:
                continue
            if population + candidate.population > threshold:
                continue
            # Candidates always neighbour a member, so the legacy contiguity re-check is implied.
            if candidate.priority > best_score:
                best, best_score = candidate, candidate.priority
        if best is None:
            break
        members.append(best.node_id)
        population += best.population
        member_ids.add(best.node_id)
        merged.add(best.node_id)
        candidates.extend(best.neighbors - merged - member_ids)
        candidates = list(set(candidates) - merged)
    return members


def merge_preclusters(nodes: list[Cluster]) -> Cluster:
    """Legacy ``_merge_nodes`` of phase 1: weighted centroid, union, most common land use."""
    if len(nodes) == 1:
        return nodes[0]
    total = sum(n.population for n in nodes)
    area = sum(n.area_km2 for n in nodes)
    if total > 0:
        x = sum(n.centroid[0] * n.population for n in nodes) / total
        y = sum(n.centroid[1] * n.population for n in nodes) / total
    else:
        x = sum(n.centroid[0] for n in nodes) / len(nodes)
        y = sum(n.centroid[1] for n in nodes) / len(nodes)
    counts: dict[str, int] = {}
    for n in nodes:
        counts[n.land_use] = counts.get(n.land_use, 0) + 1
    ids = {n.node_id for n in nodes}
    return Cluster(
        node_id=min(ids),
        centroid=(x, y),
        geometry=unary_union([n.geometry for n in nodes]),
        population=total,
        area_km2=area,
        land_use=max(counts, key=counts.__getitem__),
        cells=tuple(c for n in nodes for c in n.cells),
        neighbors=set(),  # set by contract_graph with consistent cluster ids
        priority=0.0,  # only cell priorities order phase 1
    )


def euclidean(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance between two centroids (same arithmetic as ``scipy.spatial.distance.pdist``)."""
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)
