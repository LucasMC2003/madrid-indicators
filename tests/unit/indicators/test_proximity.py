"""Proximity indicator: mean distance to the k nearest POIs per type (stage 2 S6)."""

import numpy as np
import pytest

from engine.indicators.proximity import mean_knn_distance


def test_mean_knn_distance_is_hand_computed_for_two_poi_types() -> None:
    points = np.array([[0.0, 0.0], [10.0, 0.0]])
    pharmacies = np.array([[3.0, 0.0], [0.0, 4.0], [100.0, 0.0]])  # from origin: 3, 4, 100
    schools = np.array([[0.0, 6.0], [8.0, 0.0], [0.0, 9.0]])  # from origin: 6, 8, 9

    result = mean_knn_distance(points, {"pharmacy": pharmacies, "school": schools}, k=2)

    first = ((3 + 4) / 2 + (6 + 8) / 2) / 2
    # from (10, 0): pharmacies 7 and hypot(10, 4); schools 2 and hypot(10, 6)
    second = ((7 + np.hypot(10, 4)) / 2 + (2 + np.hypot(10, 6)) / 2) / 2
    assert result.shape == (2,)
    assert result == pytest.approx([first, second])


def test_single_type_is_the_plain_knn_mean() -> None:
    result = mean_knn_distance(np.zeros((1, 2)), {"a": np.array([[1.0, 0.0], [0.0, 3.0]])}, k=2)

    assert result == pytest.approx([2.0])


def test_k_is_clipped_to_the_number_of_pois() -> None:
    result = mean_knn_distance(np.zeros((1, 2)), {"a": np.array([[2.0, 0.0]])}, k=5)

    assert result == pytest.approx([2.0])


def test_requires_at_least_one_poi_type() -> None:
    with pytest.raises(ValueError, match="POI"):
        mean_knn_distance(np.zeros((1, 2)), {}, k=5)


def test_is_deterministic_and_vectorized_over_many_points() -> None:
    rng = np.random.default_rng(1)
    points = rng.uniform(0, 5000, size=(20000, 2))
    pois = {"a": rng.uniform(0, 5000, size=(40, 2)), "b": rng.uniform(0, 5000, size=(25, 2))}

    first, second = mean_knn_distance(points, pois), mean_knn_distance(points, pois)

    assert first.shape == (20000,)
    assert np.array_equal(first, second)
