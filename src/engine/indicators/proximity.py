"""Proximity-to-services indicator (thesis §4.3.5). Implemented in stage 2 S6."""

from collections.abc import Mapping

import numpy as np

Array = np.ndarray


def mean_knn_distance(points: Array, pois_by_type: Mapping[str, Array], k: int = 5) -> Array:
    """For each point, the mean distance (m) to its ``k`` nearest POIs of each type, averaged over types
    (e.g. pharmacies and schools). Shape ``(n,)``."""
    raise NotImplementedError("stage 2 S6")
