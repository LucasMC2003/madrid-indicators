"""SCHAC2 phases 2-3: heuristic hierarchical merging with early termination (thesis §4.3.4).

Port of ``legacy/src/data_processing/models/schac2/optimized_clustering.py``. Neighbours are the
phase 1 contiguity graph contracted onto pre-cluster ids, optionally restricted by
:func:`restrict_neighbours` to pairs whose centroids are within a distance (legacy
``spatial_optimization.create_fast_spatial_graph``, kept as ``SCHAC2Params.merge_max_distance``).
"""

import logging
import math
from dataclasses import dataclass, replace

import numpy as np
from shapely.ops import unary_union

from engine.models._schac2_precluster import Cluster, euclidean

logger = logging.getLogger(__name__)

DISTANCE_SCALE_M = 100.0
SAME_LANDUSE_FACTOR = 1.5
MIXED_LANDUSE_FACTOR = 0.8
MIN_STEPS_BEFORE_EARLY_STOP = 10


@dataclass(frozen=True)
class MergeConfig:
    """Phase 2-3 parameters (legacy ``OptimizedClusteringCore``)."""

    target_clusters: int
    population_weight: float
    early_termination_threshold: float


def restrict_neighbours(clusters: list[Cluster], max_distance: float) -> list[Cluster]:
    """Legacy merge-phase graph: neighbours = intersecting geometries whose centroids are within
    ``max_distance`` metres. It replaces the phase 1 neighbour sets; ``inf`` keeps them unchanged."""
    if math.isinf(max_distance):
        return clusters
    graph: dict[int, set[int]] = {c.node_id: set() for c in clusters}
    for a in clusters:
        for b in clusters:
            if a.node_id == b.node_id or euclidean(a.centroid, b.centroid) > max_distance:
                continue
            if a.geometry.intersects(b.geometry):
                graph[a.node_id].add(b.node_id)
    return [replace(c, neighbors=graph[c.node_id]) for c in clusters]


def target_clusters(n_nodes: int, min_k: int, max_k: int, reduction_ratio: float | None) -> int:
    """Legacy ``_determine_target_clusters`` (adaptive target when no reduction ratio is set)."""
    if reduction_ratio:
        return max(min_k, min(int(n_nodes / reduction_ratio), max_k))
    if n_nodes <= 20:
        target = max(3, n_nodes // 3)
    elif n_nodes <= 100:
        target = max(5, n_nodes // 8)
    else:
        target = max(10, n_nodes // 15)
    return max(min_k, min(target, max_k))


def pair_distance(a: Cluster, b: Cluster, population_weight: float) -> float:
    """Centroid distance inflated by the relative density difference (legacy weighted distance)."""
    factor = 1.0
    if population_weight > 0:
        density_a = a.population / a.area_km2 if a.area_km2 > 0 else 0
        density_b = b.population / b.area_km2 if b.area_km2 > 0 else 0
        difference = abs(density_a - density_b) / max(density_a, density_b, 1.0)
        factor = 1.0 + population_weight * difference
    return euclidean(a.centroid, b.centroid) * factor


def merge_quality(a: Cluster, b: Cluster, distance: float) -> float:
    """Heuristic quality: close × same land use × balanced × high combined population."""
    distance_factor = 1.0 / (1.0 + distance / DISTANCE_SCALE_M)
    landuse_factor = SAME_LANDUSE_FACTOR if a.land_use == b.land_use else MIXED_LANDUSE_FACTOR
    ratio = min(a.population, b.population) / max(a.population, b.population, 1.0)
    balance_factor = 0.5 + 0.5 * ratio
    priority_factor = np.log1p(a.population + b.population) / 10.0
    return float(distance_factor * landuse_factor * balance_factor * priority_factor)


def merge_pair(a: Cluster, b: Cluster) -> Cluster:
    """Legacy phase 2 ``_merge_nodes``: land use of the more populated side, id = min id."""
    total = a.population + b.population  # > 0: only populated cells are clustered
    x = (a.centroid[0] * a.population + b.centroid[0] * b.population) / total
    y = (a.centroid[1] * a.population + b.centroid[1] * b.population) / total
    area = a.area_km2 + b.area_km2
    return Cluster(
        node_id=min(a.node_id, b.node_id),
        centroid=(x, y),
        geometry=unary_union([a.geometry, b.geometry]),
        population=total,
        area_km2=area,
        land_use=a.land_use if a.population >= b.population else b.land_use,
        cells=a.cells + b.cells,
        neighbors=(a.neighbors | b.neighbors) - {a.node_id, b.node_id},
        priority=0.0,
    )


Distances = dict[tuple[int, int], float]


def _key(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _initial_distances(nodes: list[Cluster], population_weight: float) -> Distances:
    """Weighted distance of every neighbouring pair (non-neighbours are implicitly infinite)."""
    by_id = {n.node_id: n for n in nodes}
    distances: Distances = {}
    for node in nodes:
        for other in node.neighbors:
            if other in by_id and _key(node.node_id, other) not in distances:
                distances[_key(node.node_id, other)] = pair_distance(node, by_id[other], population_weight)
    return distances


def _best_merge(nodes: list[Cluster], distances: Distances) -> tuple[int, int, float] | None:
    """Pair with the highest merge quality; ties go to the first pair in active order (legacy)."""
    position = {n.node_id: k for k, n in enumerate(nodes)}
    best, best_quality = None, -np.inf
    for i, a in enumerate(nodes):
        later = sorted(position[b] for b in a.neighbors if position.get(b, -1) > i)
        for j in later:
            b = nodes[j]
            distance = distances[_key(a.node_id, b.node_id)]
            quality = merge_quality(a, b, distance)
            if quality > best_quality:
                best, best_quality = (a.node_id, b.node_id, quality), quality
    return best


def hierarchical_merge(clusters: list[Cluster], config: MergeConfig) -> list[Cluster]:
    """Merge the best neighbouring pair until the target count or early termination.

    Distances are updated incrementally: only the pairs of the merged node are recomputed.
    """
    active = {c.node_id: c for c in clusters}
    distances = _initial_distances(clusters, config.population_weight)
    steps = 0
    while len(active) > config.target_clusters:
        best = _best_merge(list(active.values()), distances)
        if best is None:  # legacy retries the same search three times, then stops
            break
        first, second, quality = best
        if steps > MIN_STEPS_BEFORE_EARLY_STOP and quality < config.early_termination_threshold:
            logger.info("SCHAC2 early termination at step %d (quality %.4f)", steps, quality)
            break
        active = _apply_merge(active, first, second)
        distances = _update_distances(distances, active, first, second, config.population_weight)
        steps += 1
    logger.info("SCHAC2 merged %d → %d clusters in %d steps", len(clusters), len(active), steps)
    return list(active.values())


def _update_distances(
    distances: Distances, active: dict[int, Cluster], first: int, second: int, weight: float
) -> Distances:
    """Drop the pairs of the two merged nodes and add the pairs of the merged node."""
    gone = {first, second}
    kept = {k: d for k, d in distances.items() if not gone & set(k)}
    merged = active[min(first, second)]
    for other in merged.neighbors:
        if other in active:
            kept[_key(merged.node_id, other)] = pair_distance(merged, active[other], weight)
    return kept


def _apply_merge(active: dict[int, Cluster], first: int, second: int) -> dict[int, Cluster]:
    """New active mapping: neighbours re-pointed to the merged id, merged node appended last."""
    merged = merge_pair(active[first], active[second])
    updated = {}
    for node_id, node in active.items():
        if node_id in (first, second):
            continue
        if node_id in merged.neighbors:
            node = replace(node, neighbors=(node.neighbors - {first, second}) | {merged.node_id})
        updated[node_id] = node
    updated[merged.node_id] = merged
    return updated
