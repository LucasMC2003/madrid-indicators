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
    from engine.models._schac2_merge import rebuild_neighbours

    xy = np.column_stack([np.arange(n) * 100.0, np.zeros(n)])
    return rebuild_neighbours(_cells(xy, population=np.arange(1, n + 1)), 300.0)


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
