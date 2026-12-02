"""K-means population model (thesis §2.2, §4.2): population-weighted Lloyd with Voronoi regions.

Ported from ``legacy/src/data_processing/models/kmeans_clustering``. The model clusters the fine
dasymetric nodes into ``k`` aggregated nodes whose nucleus is the population-weighted centroid of
its members; the region of a node is its Voronoi cell clipped to the municipal boundary.
"""

import logging
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

from engine.models._voronoi import voronoi_regions
from engine.models.base import NODE_COLUMNS, ModelInputs, ModelOutput
from engine.spatial import coordinates, weighted_centroid

logger = logging.getLogger(__name__)

Array = np.ndarray
INIT_METHODS = ("kmeans++", "population_weighted", "random")
SELECTION_METHODS = ("silhouette", "elbow")
MIN_ELBOW_POINTS = 3
SILHOUETTE_CHUNK = 512  # rows of the pairwise distance matrix held in memory at once


@dataclass(frozen=True)
class KMeansParams:
    """Parameters of the K-means model; defaults mirror the legacy ``KMeansConfig``."""

    k: int | None = None
    k_range: tuple[int, int] = (2, 15)
    k_selection_method: str = "silhouette"
    initialization_method: str = "kmeans++"
    max_iterations: int = 300
    tolerance: float = 1e-4
    use_population_weights: bool = True
    min_population_threshold: float = 0.1
    n_trials: int = 3
    random_state: int | None = 42
    voronoi_buffer_factor: float = 0.1  # kept for config compatibility; regions clip to the boundary

    def __post_init__(self) -> None:
        if self.k_selection_method not in SELECTION_METHODS:
            raise ValueError(f"k_selection_method must be one of {SELECTION_METHODS}")
        if self.initialization_method not in INIT_METHODS:
            raise ValueError(f"initialization_method must be one of {INIT_METHODS}")
        if self.k is not None and self.k < 1:
            raise ValueError("k must be positive")
        if len(self.k_range) != 2 or not 1 < self.k_range[0] <= self.k_range[1]:
            raise ValueError("k_range must be (k_min, k_max) with 1 < k_min <= k_max")


@dataclass(frozen=True)
class _Fit:
    """Outcome of one Lloyd run, in the scaled coordinate space."""

    centroids: Array
    labels: Array
    wcss: float
    iterations: int
    converged: bool


# --- preprocessing -----------------------------------------------------------------------------


@dataclass(frozen=True)
class _Frame:
    """Isotropic affine map of metres to working units: one centre, one scale for both axes."""

    center: Array
    scale: float

    def transform(self, points: Array) -> Array:
        return (points - self.center) / self.scale


def _scale(points: Array) -> tuple[Array, _Frame]:
    """Centre on the mean and divide by one common spread, so distances stay Euclidean in metres."""
    center = points.mean(axis=0)
    spread = float(np.sqrt(points.var(axis=0).mean()))
    frame = _Frame(center, spread if spread > 0 else 1.0)
    return frame.transform(points), frame


# --- initialisation ----------------------------------------------------------------------------


def _distances(data: Array, centroids: Array) -> Array:
    """(n, k) Euclidean distances from every point to every centroid."""
    return np.linalg.norm(data[:, None, :] - centroids[None, :, :], axis=2)


def _init_centroids(
    data: Array, k: int, method: str, weights: Array | None, rng: np.random.Generator
) -> Array:
    """Initial centroids chosen among the data points."""
    n = len(data)
    if method == "random":
        return data[rng.choice(n, size=k, replace=False)].copy()
    if method == "population_weighted":
        if weights is None:
            raise ValueError("population_weighted initialization needs population weights")
        return data[rng.choice(n, size=k, replace=False, p=weights / weights.sum())].copy()
    return _kmeans_plus_plus(data, k, rng)


def _kmeans_plus_plus(data: Array, k: int, rng: np.random.Generator) -> Array:
    """k-means++: next centroid drawn with probability proportional to squared distance."""
    n = len(data)
    centroids = np.zeros((k, data.shape[1]))
    centroids[0] = data[rng.integers(0, n)]
    for c in range(1, k):
        nearest_sq = _distances(data, centroids[:c]).min(axis=1) ** 2
        total = nearest_sq.sum()
        if total <= 0:  # every point already coincides with a centroid
            centroids[c] = data[rng.integers(0, n)]
            continue
        index = int(np.searchsorted(np.cumsum(nearest_sq / total), rng.random()))
        centroids[c] = data[min(index, n - 1)]
    return centroids


# --- Lloyd iterations --------------------------------------------------------------------------


def _update_centroids(data: Array, labels: Array, previous: Array, weights: Array | None) -> Array:
    """Population-weighted mean of each cluster; an empty cluster keeps its previous centroid."""
    updated = previous.copy()
    for cluster in range(len(previous)):
        mask = labels == cluster
        if not mask.any():
            logger.warning("empty cluster %d", cluster)
            continue
        if weights is None or weights[mask].sum() == 0:
            updated[cluster] = data[mask].mean(axis=0)
        else:
            updated[cluster] = (data[mask] * weights[mask, None]).sum(axis=0) / weights[mask].sum()
    return updated


def _wcss(data: Array, centroids: Array, labels: Array, weights: Array | None = None) -> float:
    """Within-cluster sum of squared distances, population-weighted when ``weights`` is given."""
    squared = ((data - centroids[labels]) ** 2).sum(axis=1)
    return float(squared.sum() if weights is None else (squared * weights).sum())


def _lloyd(data: Array, initial: Array, weights: Array | None, params: KMeansParams) -> _Fit:
    """Lloyd's algorithm; stops when the update just applied moves no centroid beyond the tolerance."""
    centroids, converged, iteration = initial.copy(), False, 0
    for iteration in range(params.max_iterations):  # noqa: B007
        labels = _distances(data, centroids).argmin(axis=1)
        updated = _update_centroids(
            data, labels, centroids, weights if params.use_population_weights else None
        )
        movement = np.linalg.norm(updated - centroids, axis=1).max()
        centroids = updated
        if movement < params.tolerance:
            converged = True
            break
    labels = _distances(data, centroids).argmin(axis=1)
    fit_weights = weights if params.use_population_weights else None
    return _Fit(centroids, labels, _wcss(data, centroids, labels, fit_weights), iteration + 1, converged)


# --- k selection -------------------------------------------------------------------------------


def _weighted_silhouette(data: Array, labels: Array, weights: Array | None) -> float:
    """Population-weighted mean silhouette: weighted mean distances a(i), b(i) (legacy), and s(i) = 0 when
    no other member of the cluster has population (Rousseeuw; the legacy gave 1, CHANGELOG #12)."""
    classes, index = np.unique(labels, return_inverse=True)
    if len(classes) < 2:
        return 0.0
    n = len(data)
    w = np.ones(n) if weights is None else weights.astype(float)
    member_weight = np.zeros((n, len(classes)))
    member_weight[np.arange(n), index] = w
    cluster_weight = member_weight.sum(axis=0)
    scores = np.zeros(n)
    for start in range(0, n, SILHOUETTE_CHUNK):
        rows = slice(start, min(start + SILHOUETTE_CHUNK, n))
        block = np.linalg.norm(data[rows, None, :] - data[None, :, :], axis=2) @ member_weight
        own = index[rows]
        at = np.arange(len(own))
        others = w[rows]
        own_denominator = cluster_weight[own] - others
        intra = np.divide(block[at, own], own_denominator, out=np.zeros(len(own)), where=own_denominator > 0)
        mean_to_cluster = np.divide(
            block, cluster_weight, out=np.full(block.shape, np.inf), where=cluster_weight > 0
        )
        mean_to_cluster[at, own] = np.inf
        nearest = mean_to_cluster.min(axis=1)
        widest = np.maximum(intra, nearest)
        valid = np.isfinite(nearest) & (widest > 0) & (own_denominator > 0)  # singleton: s = 0
        scores[rows] = np.divide(nearest - intra, widest, out=np.zeros(len(own)), where=valid)
    return float(np.average(scores, weights=w))


def _elbow_k(ks: list[int], wcss: list[float]) -> int | None:
    """k whose (k, WCSS) point is farthest from the line joining the first and last points."""
    if len(ks) < MIN_ELBOW_POINTS:
        return None
    k_arr, w_arr = np.array(ks, dtype=float), np.array(wcss, dtype=float)
    if np.ptp(w_arr) == 0:
        return ks[0]
    points = np.column_stack([(k_arr - k_arr.min()) / np.ptp(k_arr), (w_arr - w_arr.min()) / np.ptp(w_arr)])
    start, line = points[0], points[-1] - points[0]
    length = np.linalg.norm(line)
    unit = line / length
    offsets = points - start
    projected = start + np.outer(offsets @ unit, unit)
    return ks[int(np.linalg.norm(points - projected, axis=1).argmax())]


def _select_k(data: Array, weights: Array | None, params: KMeansParams, rng: np.random.Generator) -> int:
    """Best k in ``k_range`` by silhouette or elbow, best of ``n_trials`` restarts per k."""
    lo, hi = params.k_range[0], min(params.k_range[1], len(data))
    ks = list(range(lo, hi + 1))
    wcss_by_k: list[float] = []
    silhouettes: list[float] = []
    for k in ks:
        best: _Fit | None = None
        for _ in range(params.n_trials):
            initial = _init_centroids(data, k, params.initialization_method, weights, rng)
            fit = _lloyd(data, initial, weights, params)
            if best is None or fit.wcss < best.wcss:
                best = fit
        wcss_by_k.append(best.wcss if best else 0.0)
        if params.k_selection_method == "silhouette":
            silhouettes.append(_weighted_silhouette(data, best.labels, weights) if best else 0.0)
    if params.k_selection_method == "silhouette":
        return ks[int(np.argmax(silhouettes))]
    elbow = _elbow_k(ks, wcss_by_k)
    if elbow is None:
        logger.warning("elbow undetectable on k_range %s, using the middle of the range", params.k_range)
        return (params.k_range[0] + params.k_range[1]) // 2
    return elbow


# --- model -------------------------------------------------------------------------------------


class KMeansModel:
    """K-means aggregation of the fine nodes into ``k`` population nodes (``PopulationModel``)."""

    name = "kmeans"

    def __init__(self, params: KMeansParams | None = None) -> None:
        self.params = params or KMeansParams()

    def run(self, inputs: ModelInputs) -> ModelOutput:
        """Cluster ``inputs.fine_nodes``; every fine node gets a membership and population is conserved."""
        p = self.params
        fine = inputs.fine_nodes.reset_index(drop=True)
        population = fine["population"].to_numpy(dtype=float)
        eligible = population >= p.min_population_threshold
        if eligible.sum() < 2:
            raise ValueError("K-means needs at least 2 fine nodes above min_population_threshold")
        points = coordinates(fine)
        scaled, frame = _scale(points[eligible])
        weights = population[eligible] if p.use_population_weights else None

        rng = np.random.default_rng(p.random_state)
        k = p.k if p.k is not None else _select_k(scaled, weights, p, rng)
        initial = _init_centroids(scaled, k, p.initialization_method, weights, rng)
        fit = _lloyd(scaled, initial, weights, p)

        labels = np.empty(len(fine), dtype=int)
        labels[eligible] = fit.labels
        if not eligible.all():
            labels[~eligible] = _distances(frame.transform(points[~eligible]), fit.centroids).argmin(axis=1)
        return self._build_output(inputs, fine, points, population, labels)

    def _build_output(
        self, inputs: ModelInputs, fine: gpd.GeoDataFrame, points: Array, population: Array, labels: Array
    ) -> ModelOutput:
        """Nodes, regions and membership from the final label of every fine node."""
        clusters = sorted(set(labels.tolist()))  # empty clusters are dropped
        nuclei = np.array([_nucleus(points[labels == c], population[labels == c]) for c in clusters])
        regions = voronoi_regions(nuclei, inputs.boundary)
        node_ids = [f"kmeans-{c}" for c in clusters]
        nodes = gpd.GeoDataFrame(
            {
                "node_id": node_ids,
                "section_id": _section_ids(nuclei, inputs.sections),
                "land_use": None,
                "population": [int(round(population[labels == c].sum())) for c in clusters],
                "area_m2": [float(region.area) for region in regions],
            },
            geometry=[Point(x, y) for x, y in nuclei],
            crs=fine.crs,
        )[NODE_COLUMNS]
        regions_frame = gpd.GeoDataFrame({"node_id": node_ids}, geometry=regions, crs=fine.crs)
        node_of = dict(zip(clusters, node_ids, strict=True))
        membership = pd.DataFrame(
            {"fine_node_id": fine["node_id"].to_numpy(), "node_id": [node_of[c] for c in labels]}
        )
        return ModelOutput(nodes=nodes, regions=regions_frame, membership=membership)


def _nucleus(points: Array, population: Array) -> tuple[float, float]:
    """Population-weighted centroid (arithmetic mean when the members have no population)."""
    if population.sum() <= 0:
        x, y = points.mean(axis=0)
        return float(x), float(y)
    return weighted_centroid(points, population)


def _section_ids(nuclei: Array, sections: gpd.GeoDataFrame) -> list[str | None]:
    """Section containing each nucleus (lowest index when borders touch), ``None`` when outside."""
    found: list[str | None] = []
    for x, y in nuclei:
        hits = sections.sindex.query(Point(x, y), predicate="within")
        found.append(str(sections["section_id"].iloc[int(min(hits))]) if len(hits) else None)
    return found
