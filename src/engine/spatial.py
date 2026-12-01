"""Shared spatial helpers: nearest neighbours, radius queries, weighted centroids."""

import numpy as np
from scipy.spatial import cKDTree

Array = np.ndarray


def coordinates(frame) -> Array:  # noqa: ANN001 - any GeoDataFrame/GeoSeries of points
    """(n, 2) array of point coordinates of a GeoDataFrame or GeoSeries."""
    geometry = frame.geometry if hasattr(frame, "geometry") else frame
    return np.column_stack([geometry.x.to_numpy(), geometry.y.to_numpy()])


def knn(sources: Array, targets: Array, k: int) -> tuple[Array, Array]:
    """Distances and indices of the ``k`` nearest targets for each source, nearest first.

    ``k`` is clipped to the number of targets. Shapes are ``(n_sources, k)``.
    """
    if len(targets) == 0:
        raise ValueError("knn needs at least one target")
    k = min(k, len(targets))
    distances, indices = cKDTree(targets).query(sources, k=k)
    return np.asarray(distances).reshape(len(sources), k), np.asarray(indices).reshape(len(sources), k)


def within_radius(sources: Array, targets: Array, radius: float) -> list[Array]:
    """For each source, the (sorted) indices of the targets within ``radius``."""
    found = cKDTree(targets).query_ball_point(sources, r=radius)
    return [np.sort(np.asarray(ix, dtype=int)) for ix in found]


def weighted_centroid(points: Array, weights: Array) -> tuple[float, float]:
    """Σ w·x / Σ w (thesis §2.1.2)."""
    total = float(np.sum(weights))
    if total <= 0:
        raise ValueError("weighted centroid needs a positive total weight")
    x, y = (points * weights[:, None]).sum(axis=0) / total
    return float(x), float(y)
