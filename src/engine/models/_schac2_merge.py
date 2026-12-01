"""SCHAC2 phases 2-3: heuristic hierarchical merging with early termination (thesis §4.3.4).

Port of ``legacy/src/data_processing/models/schac2/optimized_clustering.py`` and of the neighbour
rebuild in ``spatial_optimization.py`` that the legacy runs between phase 1 and phase 2.
"""

import logging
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


def rebuild_neighbours(clusters: list[Cluster], max_distance: float) -> list[Cluster]:
    """Legacy ``create_fast_spatial_graph``: neighbours = intersecting geometries whose centroids
    are within ``max_distance``. It replaces the phase 1 neighbour sets."""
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
    total = a.population + b.population
    if total > 0:
        x = (a.centroid[0] * a.population + b.centroid[0] * b.population) / total
        y = (a.centroid[1] * a.population + b.centroid[1] * b.population) / total
    else:
        x, y = (a.centroid[0] + b.centroid[0]) / 2, (a.centroid[1] + b.centroid[1]) / 2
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


def _distance_matrix(nodes: list[Cluster], population_weight: float) -> np.ndarray:
    """Legacy full matrix: weighted distance for neighbouring pairs, ``inf`` elsewhere."""
    matrix = np.full((len(nodes), len(nodes)), np.inf)
    for i, a in enumerate(nodes):
        for j in range(i + 1, len(nodes)):
            if nodes[j].node_id in a.neighbors:
                matrix[i, j] = matrix[j, i] = pair_distance(a, nodes[j], population_weight)
    return matrix


def _best_merge(nodes: list[Cluster], matrix: np.ndarray) -> tuple[int, int, float] | None:
    """Pair with the highest merge quality; ties go to the first pair in active order."""
    best, best_quality = None, -np.inf
    for i, a in enumerate(nodes):
        for j in range(i + 1, len(nodes)):
            b = nodes[j]
            if b.node_id not in a.neighbors or np.isinf(matrix[i, j]):
                continue
            quality = merge_quality(a, b, matrix[i, j])
            if quality > best_quality:
                best, best_quality = (a.node_id, b.node_id, quality), quality
    return best


def hierarchical_merge(clusters: list[Cluster], config: MergeConfig) -> list[Cluster]:
    """Merge the best neighbouring pair until the target count or early termination."""
    active = {c.node_id: c for c in clusters}
    steps = 0
    while len(active) > config.target_clusters:
        nodes = list(active.values())
        best = _best_merge(nodes, _distance_matrix(nodes, config.population_weight))
        if best is None:  # legacy retries the same search three times, then stops
            break
        first, second, quality = best
        if steps > MIN_STEPS_BEFORE_EARLY_STOP and quality < config.early_termination_threshold:
            logger.info("SCHAC2 early termination at step %d (quality %.4f)", steps, quality)
            break
        active = _apply_merge(active, first, second)
        steps += 1
    logger.info("SCHAC2 merged %d → %d clusters in %d steps", len(clusters), len(active), steps)
    return list(active.values())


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
