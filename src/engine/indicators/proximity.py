"""Proximity-to-services indicator (thesis §4.3.5). Implemented in stage 2 S6."""

from collections.abc import Mapping

import numpy as np

from engine.spatial import knn

Array = np.ndarray


def mean_knn_distance(points: Array, pois_by_type: Mapping[str, Array], k: int = 5) -> Array:
    """For each point, the mean distance (m) to its ``k`` nearest POIs of each type, averaged over types
    (e.g. pharmacies and schools). Shape ``(n,)``.

    ``k`` is clipped to the number of POIs of a type. Types are averaged with equal weight.
    """
    if not pois_by_type:
        raise ValueError("at least one POI type is required")
    per_type = [
        knn(points, np.asarray(pois, dtype=float), k)[0].mean(axis=1) for pois in pois_by_type.values()
    ]
    return np.mean(per_type, axis=0)
