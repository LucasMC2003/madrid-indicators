"""Unit tests of the K-means model (stage 2 S2)."""

import numpy as np
import pytest

from engine.models.kmeans import KMeansModel, KMeansParams

SYNTHETIC_PARAMS = KMeansParams(k=2, min_population_threshold=1.0)


def _global_state() -> np.ndarray:
    return np.random.get_state()[1].copy()


def test_run_leaves_the_global_random_state_untouched(synthetic_inputs) -> None:
    np.random.seed(999)
    before = _global_state()

    KMeansModel(SYNTHETIC_PARAMS).run(synthetic_inputs)

    assert np.array_equal(_global_state(), before)


def test_run_ignores_the_global_random_seed(synthetic_inputs) -> None:
    np.random.seed(1)
    first = KMeansModel(SYNTHETIC_PARAMS).run(synthetic_inputs)
    np.random.seed(2)
    second = KMeansModel(SYNTHETIC_PARAMS).run(synthetic_inputs)

    assert first.membership.equals(second.membership)
    assert np.array_equal(first.nodes.geometry.x, second.nodes.geometry.x)


def _elongated_inputs(synthetic_inputs):
    """Points on a 10 km x 1 km strip: axis lengths differ tenfold, so anisotropic scaling bites."""
    import geopandas as gpd
    from shapely.geometry import box

    rng = np.random.default_rng(3)
    xy = np.column_stack([rng.uniform(0, 10_000, 300), rng.uniform(0, 1_000, 300)])
    fine = gpd.GeoDataFrame(
        {
            "node_id": [f"e{i:03d}" for i in range(300)],
            "section_id": "2803501001",
            "land_use": "V",
            "population": 5,
            "area_m2": 400.0,
        },
        geometry=gpd.points_from_xy(xy[:, 0], xy[:, 1]),
        crs="EPSG:25830",
    )
    from dataclasses import replace

    return replace(synthetic_inputs, fine_nodes=fine, boundary=box(0, 0, 10_000, 1_000))


def test_every_node_belongs_to_the_nearest_nucleus_in_metres(synthetic_inputs) -> None:
    inputs = _elongated_inputs(synthetic_inputs)

    out = KMeansModel(KMeansParams(k=6, min_population_threshold=1.0)).run(inputs)

    nuclei = np.column_stack([out.nodes.geometry.x, out.nodes.geometry.y])
    points = np.column_stack([inputs.fine_nodes.geometry.x, inputs.fine_nodes.geometry.y])
    nearest = np.linalg.norm(points[:, None] - nuclei[None], axis=2).argmin(axis=1)
    assigned = out.membership["node_id"].map(dict(zip(out.nodes["node_id"], range(len(nuclei)), strict=True)))
    assert (nearest == assigned.to_numpy()).all()


def test_wcss_is_weighted_by_population_like_the_centroid_update() -> None:
    from engine.models.kmeans import _update_centroids, _wcss

    data = np.array([[0.0, 0.0], [10.0, 0.0]])
    weights = np.array([1.0, 9.0])
    labels = np.array([0, 0])
    centroid = _update_centroids(data, labels, np.zeros((1, 2)), weights)

    assert centroid[0, 0] == pytest.approx(9.0)
    assert _wcss(data, centroid, labels, weights) == pytest.approx(1 * 81 + 9 * 1)


def test_empty_cluster_keeps_its_previous_centroid() -> None:
    from engine.models.kmeans import _update_centroids

    data = np.array([[0.0, 0.0], [2.0, 0.0]])
    previous = np.array([[1.0, 0.0], [50.0, 50.0]])

    updated = _update_centroids(data, np.array([0, 0]), previous, np.array([1.0, 1.0]))

    assert updated[1].tolist() == [50.0, 50.0]


def test_convergence_is_tested_on_the_current_update() -> None:
    from engine.models.kmeans import _lloyd

    data = np.array([[0.0, 0.0], [2.0, 0.0], [10.0, 0.0], [12.0, 0.0]])
    fixed_point = np.array([[1.0, 0.0], [11.0, 0.0]])

    fit = _lloyd(data, fixed_point, np.ones(4), KMeansParams())

    assert fit.converged
    assert fit.iterations == 1
    assert fit.centroids.tolist() == fixed_point.tolist()
