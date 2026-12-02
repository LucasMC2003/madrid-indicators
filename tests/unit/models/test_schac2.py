"""Unit tests of the SCHAC2 port (engine.models.schac2 and its private phase modules)."""

from dataclasses import replace

import numpy as np
import pytest

from engine.models._schac2_precluster import PreclusterConfig, cell_graph, initial_cells, precluster


def _cells(xy: np.ndarray, population: np.ndarray | None = None, land_use: list[str] | None = None):
    population = np.full(len(xy), 5) if population is None else population
    land_use = ["V"] * len(xy) if land_use is None else land_use
    return initial_cells(np.arange(len(xy)), xy, population, land_use)


def _brute_force_graph(xy: np.ndarray, max_distance: float, contiguity: bool) -> dict[int, set[int]]:
    graph: dict[int, set[int]] = {i: set() for i in range(len(xy))}
    for a in range(len(xy)):
        for b in range(len(xy)):
            dx, dy = np.abs(xy[a] - xy[b])
            touching = dx <= 100 and dy <= 100
            if a != b and np.hypot(dx, dy) <= max_distance and (touching or not contiguity):
                graph[a].add(b)
    return graph


@pytest.mark.parametrize("contiguity", [True, False])
def test_cell_graph_matches_brute_force(contiguity: bool) -> None:
    xy = np.random.default_rng(3).uniform(0, 800, size=(120, 2))
    graph = cell_graph(_cells(xy), max_distance=250.0, contiguity=contiguity)
    assert graph == _brute_force_graph(xy, 250.0, contiguity)


def test_precluster_neighbours_reference_existing_preclusters(carabana_inputs) -> None:
    fine = carabana_inputs.fine_nodes
    populated = np.flatnonzero(fine["population"].to_numpy() > 0)
    xy = np.column_stack([fine.geometry.x, fine.geometry.y])[populated]
    cells = initial_cells(
        populated, xy, fine["population"].to_numpy()[populated], fine["land_use"].to_numpy()[populated]
    )
    config = PreclusterConfig(0.08, 300.0, contiguity_requirement=True, same_landuse_only=True)
    clusters = precluster(cells, config)
    ids = {c.node_id for c in clusters}
    for cluster in clusters:
        assert cluster.neighbors <= ids - {cluster.node_id}
        for other in cluster.neighbors:
            assert cluster.node_id in next(c for c in clusters if c.node_id == other).neighbors


def test_priority_score_normalizes_population_and_density() -> None:
    from engine.models._schac2_precluster import priority_scores

    population = np.array([1.0, 5.0, 10.0])
    area_km2 = np.array([0.01, 0.01, 0.1])  # densities 100, 500, 100 people/km²
    scores = priority_scores(population, area_km2)
    expected = 0.7 * np.array([0.0, 4 / 9, 1.0]) + 0.3 * np.array([0.0, 1.0, 0.0])
    np.testing.assert_allclose(scores, expected)
    assert scores.min() >= 0 and scores.max() <= 1


def test_priority_score_of_identical_cells_is_zero() -> None:
    from engine.models._schac2_precluster import priority_scores

    np.testing.assert_array_equal(priority_scores(np.array([3.0, 3.0]), np.array([0.01, 0.01])), [0, 0])


def _chain(n: int):
    from dataclasses import replace

    xy = np.column_stack([np.arange(n) * 100.0, np.zeros(n)])
    cells = _cells(xy, population=np.arange(1, n + 1))
    graph = cell_graph(cells, 300.0, contiguity=True)
    return [replace(c, neighbors=graph[c.node_id]) for c in cells]


def test_merge_updates_distances_incrementally(monkeypatch: pytest.MonkeyPatch) -> None:
    from engine.models import _schac2_merge as merge

    calls = {"n": 0}
    original = merge.pair_distance

    def counting(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(merge, "pair_distance", counting)
    result = merge.hierarchical_merge(_chain(30), merge.MergeConfig(1, 0.3, 0.0))
    assert len(result) == 1
    # 29 initial edges + at most 2 new edges per merge (chain); a rebuild per merge costs ~435.
    assert calls["n"] <= 29 + 2 * 29


def _chain_inputs(n: int, population: int = 5, land_use: list[str] | None = None):
    import geopandas as gpd
    from shapely.geometry import box

    from engine.models.base import ModelInputs

    xy = np.column_stack([50.0 + np.arange(n) * 100.0, np.full(n, 50.0)])
    boundary = box(0, 0, n * 100.0, 100.0)
    fine = gpd.GeoDataFrame(
        {
            "node_id": [f"c{i:03d}" for i in range(n)],
            "section_id": "2803501001",
            "land_use": land_use or ["V"] * n,
            "population": [population] * n,
            "area_m2": 10_000.0,
        },
        geometry=gpd.points_from_xy(xy[:, 0], xy[:, 1]),
        crs="EPSG:25830",
    )
    sections = gpd.GeoDataFrame({"section_id": ["2803501001"]}, geometry=[boundary], crs="EPSG:25830")
    return ModelInputs(cmun="28035", fine_nodes=fine, sections=sections, boundary=boundary)


def test_merge_filter_blocks_distant_contiguous_preclusters_by_default() -> None:
    from engine.models.schac2 import SCHAC2Model, SCHAC2Params

    # Two pre-clusters of 10 cells each: contiguous, but centroids 1 km apart (> 300 m).
    params = SCHAC2Params(
        population_threshold_pct=0.5, min_clusters=1, max_clusters=1, max_search_distance=300.0
    )
    assert len(SCHAC2Model(params).run(_chain_inputs(20)).nodes) == 2  # legacy filter (default)

    unfiltered = SCHAC2Model(replace(params, merge_max_distance=float("inf"))).run(_chain_inputs(20))
    assert len(unfiltered.nodes) == 1  # pure contiguity

    explicit = SCHAC2Model(replace(params, merge_max_distance=2000.0)).run(_chain_inputs(20))
    assert len(explicit.nodes) == 1  # filter wider than the 1 km gap


def test_toml_defaults_and_carabana_configuration() -> None:
    from engine.models.base import load_params
    from engine.models.schac2 import SCHAC2Params

    assert load_params(SCHAC2Params) == SCHAC2Params()
    carabana = load_params(SCHAC2Params, cmun="28035")
    assert carabana == SCHAC2Params(
        top_n_priority_nodes=30,
        population_threshold_pct=0.08,
        max_preclusters_per_landuse=8,
        min_clusters=5,
        max_clusters=20,
        target_reduction_ratio=15.0,
        max_search_distance=300.0,
        population_weight=0.4,
        early_termination_threshold=0.02,
        min_population_threshold=1.0,
        land_use_constraint=True,
        contiguity_requirement=True,
        random_state=42,
    )


# --- properties of the full model ------------------------------------------------------------------

CARABANA_PARAMS = {
    "top_n_priority_nodes": 30,
    "population_threshold_pct": 0.08,
    "max_preclusters_per_landuse": 8,
    "min_clusters": 5,
    "max_clusters": 20,
    "target_reduction_ratio": 15.0,
    "max_search_distance": 300.0,
    "population_weight": 0.4,
    "early_termination_threshold": 0.02,
}


def _run(inputs, **overrides):
    from engine.models.schac2 import SCHAC2Model, SCHAC2Params

    return SCHAC2Model(SCHAC2Params(**overrides)).run(inputs)


@pytest.fixture(scope="module")
def carabana_output(carabana_inputs):
    return _run(carabana_inputs, **CARABANA_PARAMS)


@pytest.mark.parametrize("case", ["carabana", "synthetic"])
def test_population_is_conserved(case, carabana_inputs, synthetic_inputs) -> None:
    from engine.models.base import finalize_nodes

    inputs = carabana_inputs if case == "carabana" else synthetic_inputs
    nodes = finalize_nodes(inputs, _run(inputs, **CARABANA_PARAMS), run_id="r0")
    assert int(nodes["population"].sum()) == int(inputs.fine_nodes["population"].sum())
    assert (nodes["population"] > 0).all()


def test_runs_are_deterministic(carabana_inputs, carabana_output) -> None:
    from pandas.testing import assert_frame_equal

    again = _run(carabana_inputs, **CARABANA_PARAMS)
    assert_frame_equal(again.nodes, carabana_output.nodes)
    assert_frame_equal(again.regions, carabana_output.regions)
    assert_frame_equal(again.membership, carabana_output.membership)


def test_membership_covers_every_fine_node_once(carabana_inputs, carabana_output) -> None:
    membership = carabana_output.membership
    assert len(membership) == len(carabana_inputs.fine_nodes)
    assert list(membership["fine_node_id"]) == list(carabana_inputs.fine_nodes["node_id"])
    assert set(membership["node_id"]) == set(carabana_output.nodes["node_id"])


def test_zero_population_nodes_join_the_nearest_populated_cluster(synthetic_inputs) -> None:
    output = _run(synthetic_inputs, **CARABANA_PARAMS)
    fine, membership = synthetic_inputs.fine_nodes, output.membership
    strip = membership[fine["land_use"].to_numpy() == "I"]
    assert len(strip) == 10 and strip["node_id"].isin(output.nodes["node_id"]).all()
    assert set(output.nodes["land_use"]) == {"V"}  # zero-population cells are never clustered


def _populated_member_xy(inputs, output):
    fine = inputs.fine_nodes
    mask = fine["population"].to_numpy() > 0
    xy = np.column_stack([fine.geometry.x, fine.geometry.y])
    owners = output.membership["node_id"].to_numpy()
    for node_id in output.nodes["node_id"]:
        yield node_id, xy[mask & (owners == node_id)], fine["land_use"].to_numpy()[mask & (owners == node_id)]


def test_every_cluster_is_contiguous(carabana_inputs, carabana_output) -> None:
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    for _, xy, _ in _populated_member_xy(carabana_inputs, carabana_output):
        graph = cell_graph(_cells(xy), max_distance=300.0, contiguity=True)
        rows = [a for a, ns in graph.items() for _ in ns]
        cols = [b for ns in graph.values() for b in ns]
        adjacency = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(xy), len(xy)))
        assert connected_components(adjacency, directed=False)[0] == 1


def test_preclusters_have_a_single_land_use_when_constrained(carabana_inputs) -> None:
    """Thesis §4.3.4: the land-use constraint applies to phase 1. Phase 2 only *prefers* equal
    land use (factor 1.5 vs 0.8), so final clusters may mix land uses (legacy and thesis)."""
    fine = carabana_inputs.fine_nodes
    populated = np.flatnonzero(fine["population"].to_numpy() > 0)
    land_use = fine["land_use"].to_numpy()
    xy = np.column_stack([fine.geometry.x, fine.geometry.y])[populated]
    cells = initial_cells(populated, xy, fine["population"].to_numpy()[populated], land_use[populated])
    for same_landuse, pure in [(True, True), (False, False)]:
        clusters = precluster(cells, PreclusterConfig(0.08, 300.0, True, same_landuse))
        purity = [len(set(land_use[list(c.cells)])) == 1 for c in clusters]
        assert all(purity) is pure


def test_regions_are_valid_polygons_inside_the_boundary(carabana_inputs, carabana_output) -> None:
    regions = carabana_output.regions
    boundary = carabana_inputs.boundary
    assert list(regions["node_id"]) == list(carabana_output.nodes["node_id"])
    assert regions.geometry.is_valid.all()
    assert regions.geom_type.isin(["Polygon", "MultiPolygon"]).all()
    assert (regions.geometry.difference(boundary).area < 1e-6).all()
    np.testing.assert_allclose(carabana_output.nodes["area_m2"], regions.geometry.area)


def test_nodes_follow_the_contract(carabana_output) -> None:
    from engine.models.base import NODE_COLUMNS

    nodes = carabana_output.nodes
    assert list(nodes.columns) == NODE_COLUMNS
    assert (nodes.geom_type == "Point").all()
    assert nodes["node_id"].str.fullmatch(r"schac2-\d+").all()
    assert (nodes["section_id"] == "2803501001").all()


def test_adaptive_target_and_contiguity_off_run(synthetic_inputs) -> None:
    output = _run(synthetic_inputs, contiguity_requirement=False, max_search_distance=150.0)
    assert int(output.nodes["population"].sum()) == 200


@pytest.mark.parametrize(
    ("n_nodes", "ratio", "expected"),
    [(9, None, 3), (60, None, 7), (300, None, 20), (40, 15.0, 3), (400, 10.0, 30)],
)
def test_target_clusters(n_nodes: int, ratio: float | None, expected: int) -> None:
    from engine.models._schac2_merge import target_clusters

    assert target_clusters(n_nodes, 3, 30, ratio) == expected


def test_land_use_constraint_off_lets_phase_1_mix(synthetic_inputs) -> None:
    mixed = _chain_inputs(6, land_use=["V", "M", "V", "M", "V", "M"])
    constrained = _run(mixed, population_threshold_pct=0.5, min_clusters=6, max_clusters=6)
    free = _run(
        mixed,
        population_threshold_pct=0.5,
        min_clusters=1,
        max_clusters=1,
        land_use_constraint=False,
        merge_max_distance=float("inf"),
    )
    assert len(constrained.nodes) == 6 and len(free.nodes) == 1


def test_nucleus_outside_every_section_has_no_section(synthetic_inputs) -> None:
    from dataclasses import replace

    from shapely.geometry import box

    sections = synthetic_inputs.sections.assign(geometry=[box(5000, 5000, 6000, 6000)])
    output = _run(replace(synthetic_inputs, sections=sections), **CARABANA_PARAMS)
    assert output.nodes["section_id"].isna().all()
    empty = _run(replace(synthetic_inputs, sections=sections.iloc[:0]), **CARABANA_PARAMS)
    assert empty.nodes["section_id"].isna().all()


def test_unpopulated_or_disjoint_inputs_raise(synthetic_inputs) -> None:
    from dataclasses import replace

    from shapely.geometry import box

    empty = synthetic_inputs.fine_nodes.assign(population=0)
    with pytest.raises(ValueError, match="populated"):
        _run(replace(synthetic_inputs, fine_nodes=empty))
    with pytest.raises(ValueError, match="boundary"):
        _run(replace(synthetic_inputs, boundary=box(5000, 5000, 6000, 6000)))


@pytest.mark.slow
def test_carabana_runs_within_budget(carabana_inputs) -> None:
    import time

    start = time.perf_counter()
    _run(carabana_inputs, **CARABANA_PARAMS)
    assert time.perf_counter() - start < 30


def test_merging_stops_early_or_when_no_neighbouring_pair_is_left() -> None:
    from dataclasses import replace

    from engine.models._schac2_merge import MergeConfig, hierarchical_merge

    early = hierarchical_merge(_chain(30), MergeConfig(1, 0.3, early_termination_threshold=10.0))
    assert len(early) == 30 - 11  # 11 merges always happen before the quality check applies
    two_islands = [replace(c, neighbors=set()) for c in _chain(4)]
    assert len(hierarchical_merge(two_islands, MergeConfig(1, 0.3, 0.0))) == 4
    assert cell_graph([], 300.0, contiguity=True) == {}
