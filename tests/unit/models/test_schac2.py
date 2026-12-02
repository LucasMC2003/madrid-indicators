"""Unit tests of the SCHAC2 port (engine.models.schac2 and its private phase modules)."""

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


def test_contiguous_preclusters_are_neighbours_whatever_their_centroid_distance() -> None:
    from engine.models.schac2 import SCHAC2Model, SCHAC2Params

    # Two pre-clusters of 10 cells each: contiguous, but centroids 1 km apart (> 300 m).
    params = SCHAC2Params(
        population_threshold_pct=0.5, min_clusters=1, max_clusters=1, max_search_distance=300.0
    )
    output = SCHAC2Model(params).run(_chain_inputs(20))
    assert len(output.nodes) == 1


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
