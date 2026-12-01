"""Shared spatial helpers (stage 2 S0)."""

import numpy as np
import pytest

from engine.spatial import knn, weighted_centroid, within_radius


def test_knn_returns_sorted_distances_and_indices() -> None:
    sources = np.array([[0.0, 0.0]])
    targets = np.array([[3.0, 4.0], [1.0, 0.0], [10.0, 0.0]])

    distances, indices = knn(sources, targets, k=2)

    assert indices.tolist() == [[1, 0]]
    assert distances.tolist() == [[1.0, 5.0]]


def test_knn_clips_k_to_the_number_of_targets() -> None:
    distances, indices = knn(np.zeros((2, 2)), np.array([[1.0, 0.0]]), k=5)

    assert distances.shape == (2, 1)
    assert indices.tolist() == [[0], [0]]


def test_within_radius_lists_targets_per_source() -> None:
    result = within_radius(
        np.array([[0.0, 0.0], [100.0, 0.0]]), np.array([[1.0, 0.0], [2.0, 0.0], [99.0, 0.0]]), 5.0
    )

    assert [sorted(r.tolist()) for r in result] == [[0, 1], [2]]


def test_weighted_centroid() -> None:
    x, y = weighted_centroid(np.array([[0.0, 0.0], [10.0, 0.0]]), np.array([1.0, 3.0]))

    assert (x, y) == pytest.approx((7.5, 0.0))


def test_weighted_centroid_rejects_zero_total_weight() -> None:
    with pytest.raises(ValueError):
        weighted_centroid(np.array([[0.0, 0.0]]), np.array([0.0]))
