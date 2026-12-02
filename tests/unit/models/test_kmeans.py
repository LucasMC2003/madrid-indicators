"""Unit tests of the K-means model (stage 2 S2)."""

from dataclasses import replace

import numpy as np
import pytest
from shapely.geometry import box

from engine.models.base import NODE_COLUMNS, finalize_nodes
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


# --- configuration -----------------------------------------------------------------------------


def test_default_config_file_equals_the_dataclass_defaults() -> None:
    from engine.models.base import load_params

    assert load_params(KMeansParams) == KMeansParams()


def test_carabana_override_reproduces_the_thesis_configuration() -> None:
    from engine.models.base import load_params

    params = load_params(KMeansParams, cmun="28035")

    assert params == KMeansParams(
        k=None,
        k_range=(2, 8),
        k_selection_method="silhouette",
        initialization_method="kmeans++",
        max_iterations=300,
        tolerance=1e-4,
        use_population_weights=True,
        min_population_threshold=1.0,
        n_trials=3,
        random_state=42,
        voronoi_buffer_factor=0.1,
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"k_selection_method": "gap"},
        {"initialization_method": "furthest"},
        {"k": 0},
        {"k_range": (1, 5)},
        {"k_range": (6, 3)},
    ],
)
def test_invalid_parameters_are_rejected(kwargs) -> None:
    with pytest.raises(ValueError):
        KMeansParams(**kwargs)


# --- model behaviour ---------------------------------------------------------------------------


def _check_contract(inputs, output) -> None:
    nodes = finalize_nodes(inputs, output, run_id="t")
    assert nodes["population"].sum() == inputs.fine_nodes["population"].sum()
    assert set(output.membership["fine_node_id"]) == set(inputs.fine_nodes["node_id"])
    assert set(output.membership["node_id"]) == set(output.nodes["node_id"])


def test_two_blobs_select_two_or_three_clusters_by_silhouette(synthetic_inputs) -> None:
    out = KMeansModel(KMeansParams(k_range=(2, 6), min_population_threshold=1.0)).run(synthetic_inputs)

    assert len(out.nodes) in (2, 3)
    _check_contract(synthetic_inputs, out)


def test_elbow_selection_returns_a_k_inside_the_range(synthetic_inputs) -> None:
    params = KMeansParams(k_range=(2, 6), k_selection_method="elbow", min_population_threshold=1.0)

    out = KMeansModel(params).run(synthetic_inputs)

    assert 2 <= len(out.nodes) <= 6
    _check_contract(synthetic_inputs, out)


def test_elbow_falls_back_to_the_middle_of_a_two_value_range(synthetic_inputs) -> None:
    params = KMeansParams(k_range=(2, 3), k_selection_method="elbow", min_population_threshold=1.0)

    out = KMeansModel(params).run(synthetic_inputs)

    assert len(out.nodes) == 2  # (2 + 3) // 2


@pytest.mark.parametrize("method", ["kmeans++", "population_weighted", "random"])
def test_every_initialization_method_conserves_population(synthetic_inputs, method) -> None:
    params = KMeansParams(k=3, initialization_method=method, min_population_threshold=1.0)

    out = KMeansModel(params).run(synthetic_inputs)

    _check_contract(synthetic_inputs, out)


def test_unweighted_clustering_is_supported(synthetic_inputs) -> None:
    params = KMeansParams(k=2, use_population_weights=False, min_population_threshold=1.0)

    _check_contract(synthetic_inputs, KMeansModel(params).run(synthetic_inputs))


def test_population_weighted_initialization_needs_weights(synthetic_inputs) -> None:
    params = KMeansParams(k=2, initialization_method="population_weighted", use_population_weights=False)

    with pytest.raises(ValueError, match="weights"):
        KMeansModel(params).run(synthetic_inputs)


def test_two_runs_are_identical(carabana_inputs) -> None:
    params = KMeansParams(k_range=(2, 5), min_population_threshold=1.0)

    first = KMeansModel(params).run(carabana_inputs)
    second = KMeansModel(params).run(carabana_inputs)

    assert first.nodes.equals(second.nodes)
    assert first.membership.equals(second.membership)
    assert first.regions.geometry.equals(second.regions.geometry)


def test_nodes_below_the_threshold_still_get_a_membership_and_keep_their_population(
    synthetic_inputs,
) -> None:
    fine = synthetic_inputs.fine_nodes.copy()
    fine.loc[fine.index[:5], "population"] = 1  # below the threshold of 3
    fine.loc[fine.index[5:40], "population"] = 5
    inputs = replace(synthetic_inputs, fine_nodes=fine)

    out = KMeansModel(KMeansParams(k=2, min_population_threshold=3.0)).run(inputs)

    _check_contract(inputs, out)
    assert out.nodes["population"].sum() == fine["population"].sum()


def test_regions_lie_inside_the_boundary_and_areas_match(carabana_inputs) -> None:
    out = KMeansModel(KMeansParams(k=4, min_population_threshold=1.0)).run(carabana_inputs)

    boundary = carabana_inputs.boundary
    assert all(boundary.buffer(1e-6).contains(region) for region in out.regions.geometry)
    assert out.nodes["area_m2"].tolist() == pytest.approx(out.regions.geometry.area.tolist())
    assert out.nodes["area_m2"].sum() == pytest.approx(boundary.area, rel=1e-6)


def test_nodes_follow_the_contract_columns(synthetic_inputs) -> None:
    out = KMeansModel(SYNTHETIC_PARAMS).run(synthetic_inputs)

    assert list(out.nodes.columns) == NODE_COLUMNS
    assert out.nodes["node_id"].str.startswith("kmeans-").all()
    assert out.nodes["land_use"].isna().all()
    assert (out.nodes["section_id"] == "2803501001").all()
    assert (out.nodes.geometry.geom_type == "Point").all()


def test_nucleus_is_the_population_weighted_centroid_of_its_members(synthetic_inputs) -> None:
    out = KMeansModel(SYNTHETIC_PARAMS).run(synthetic_inputs)
    fine = synthetic_inputs.fine_nodes.merge(out.membership, left_on="node_id", right_on="fine_node_id")

    for node in out.nodes.itertuples():
        members = fine[fine["node_id_y"] == node.node_id]
        x = np.average(members.geometry.x, weights=members["population"])
        assert node.geometry.x == pytest.approx(x)


def test_nucleus_outside_every_section_has_no_section(synthetic_inputs) -> None:
    far = synthetic_inputs.sections.copy()
    far["geometry"] = [box(5000, 5000, 6000, 6000)]
    inputs = replace(synthetic_inputs, sections=far)

    out = KMeansModel(SYNTHETIC_PARAMS).run(inputs)

    assert out.nodes["section_id"].isna().all()


def test_single_cluster_owns_the_whole_boundary(synthetic_inputs) -> None:
    out = KMeansModel(KMeansParams(k=1, min_population_threshold=1.0)).run(synthetic_inputs)

    assert out.nodes["area_m2"].tolist() == [pytest.approx(synthetic_inputs.boundary.area)]


def test_too_few_populated_nodes_raise(synthetic_inputs) -> None:
    with pytest.raises(ValueError, match="at least 2"):
        KMeansModel(KMeansParams(k=2, min_population_threshold=100.0)).run(synthetic_inputs)


def test_silhouette_of_a_single_cluster_is_zero() -> None:
    from engine.models.kmeans import _weighted_silhouette

    assert _weighted_silhouette(np.zeros((3, 2)), np.zeros(3, dtype=int), None) == 0.0


def test_silhouette_is_high_for_well_separated_clusters() -> None:
    from engine.models.kmeans import _weighted_silhouette

    data = np.array([[0.0, 0], [1, 0], [100, 0], [101, 0]])

    score = _weighted_silhouette(data, np.array([0, 0, 1, 1]), np.ones(4))

    assert score > 0.95


def test_silhouette_of_a_singleton_cluster_is_zero() -> None:
    """Rousseeuw (1987): s(i) = 0 when i is alone in its cluster (the legacy gave 1, rewarding k values
    that isolate one outlier; review S10). Labels [0, 0, 0, 1], unit weights: only the three members of
    cluster 0 contribute, each with s = 1 - a/b."""
    from engine.models.kmeans import _weighted_silhouette

    data = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0], [100.0, 0.0]])
    a = np.array([1.5, 1.0, 1.5])
    b = np.array([100.0, 99.0, 98.0])
    expected = ((b - a) / b).sum() / 4
    assert _weighted_silhouette(data, np.array([0, 0, 0, 1]), np.ones(4)) == pytest.approx(expected)


def test_node_whose_cluster_mates_have_no_population_counts_as_a_singleton() -> None:
    from engine.models.kmeans import _weighted_silhouette

    data = np.array([[0.0, 0.0], [1.0, 0.0], [50.0, 0.0], [51.0, 0.0]])
    score = _weighted_silhouette(data, np.array([0, 0, 1, 1]), np.array([5.0, 0.0, 5.0, 0.0]))
    assert score == pytest.approx(0.0)


def _reference_silhouette(data, labels, weights) -> float:
    """The pre-T0c implementation, verbatim: one pairwise-distance pass per labelling (np.linalg.norm)."""
    chunk = 512
    classes, index = np.unique(labels, return_inverse=True)
    if len(classes) < 2:
        return 0.0
    n = len(data)
    w = np.ones(n) if weights is None else weights.astype(float)
    member_weight = np.zeros((n, len(classes)))
    member_weight[np.arange(n), index] = w
    cluster_weight = member_weight.sum(axis=0)
    scores = np.zeros(n)
    for start in range(0, n, chunk):
        rows = slice(start, min(start + chunk, n))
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
        valid = np.isfinite(nearest) & (widest > 0) & (own_denominator > 0)
        scores[rows] = np.divide(nearest - intra, widest, out=np.zeros(len(own)), where=valid)
    return float(np.average(scores, weights=w))


@pytest.mark.parametrize("weighted", [True, False])
def test_silhouettes_of_many_labellings_equal_the_one_at_a_time_reference_bit_for_bit(weighted) -> None:
    """T0c: one distance pass shared by every k must not change a single bit of any score."""
    from engine.models.kmeans import _weighted_silhouettes

    rng = np.random.default_rng(7)
    n = 1300  # not a multiple of the 512-row chunk
    data = rng.normal(size=(n, 2)) * [3.0, 1.0]
    weights = rng.integers(0, 40, size=n).astype(float) if weighted else None
    labellings = [rng.integers(0, k, size=n) for k in (2, 3, 5, 9)]
    labellings.append(np.zeros(n, dtype=int))  # a single cluster scores 0
    singleton = labellings[1].copy()
    singleton[0] = 9  # a cluster with one member
    labellings.append(singleton)

    expected = [_reference_silhouette(data, labels, weights) for labels in labellings]

    assert _weighted_silhouettes(data, labellings, weights) == expected


def test_point_to_centroid_distances_equal_numpy_norm_bit_for_bit() -> None:
    """Characterization pinned before T0c: Lloyd's assignment distances keep numpy's norm arithmetic."""
    from engine.models.kmeans import _distances

    rng = np.random.default_rng(3)
    data, centroids = rng.normal(size=(1000, 2)) * 1e3, rng.normal(size=(7, 2)) * 1e3

    expected = np.linalg.norm(data[:, None, :] - centroids[None, :, :], axis=2)

    assert np.array_equal(_distances(data, centroids), expected)
