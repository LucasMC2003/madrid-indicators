"""Golden master of the engine K-means on Carabaña.

Commit 1 of S2 reproduced ``expected_legacy_*`` exactly. Each later fix changes numbers on purpose, so
this test pins the latest versioned expectation (``LATEST``); the frozen legacy package keeps being
pinned against ``expected_legacy_*`` by ``test_golden_master_kmeans.py`` and the deltas are recorded
in the fix commits and ``docs/CHANGELOG.md``.
"""

import numpy as np
import pandas as pd
import pytest

from engine.config import Settings
from engine.models.base import finalize_nodes
from engine.models.kmeans import KMeansModel, KMeansParams

FIXTURES = Settings().data_dir / "fixtures-private" / "carabana" / "kmeans"

pytestmark = [
    pytest.mark.private,
    pytest.mark.skipif(not FIXTURES.is_dir(), reason=f"private fixtures missing: {FIXTURES}"),
]
RTOL = 1e-6
LATEST = "v5_convergence"


def carabana_params() -> KMeansParams:
    """Legacy Carabaña configuration (see test_golden_master_kmeans.py)."""
    return KMeansParams(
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


@pytest.fixture(scope="module")
def output(carabana_inputs):
    return KMeansModel(carabana_params()).run(carabana_inputs)


def test_reproduces_latest_centroids(output) -> None:
    expected = pd.read_csv(FIXTURES / f"expected_{LATEST}_centroids.csv")
    nodes = output.nodes.reset_index(drop=True)

    assert len(nodes) == len(expected)
    np.testing.assert_allclose(nodes.geometry.x, expected["centroid_x"], rtol=RTOL)
    np.testing.assert_allclose(nodes.geometry.y, expected["centroid_y"], rtol=RTOL)
    np.testing.assert_allclose(nodes["population"], expected["cluster_population"], rtol=RTOL)


def test_reproduces_latest_cluster_assignment(output) -> None:
    expected = pd.read_csv(FIXTURES / f"expected_{LATEST}_clusters.csv")
    member_of = output.membership.set_index("fine_node_id")["node_id"]

    actual = member_of.loc[expected["node_id"]].to_numpy()

    assert actual.tolist() == [f"kmeans-{c}" for c in expected["cluster_id"]]


def test_conserves_population_and_covers_every_fine_node(carabana_inputs, output) -> None:
    nodes = finalize_nodes(carabana_inputs, output, run_id="test")

    assert nodes["population"].sum() == carabana_inputs.fine_nodes["population"].sum()
    assert len(output.membership) == len(carabana_inputs.fine_nodes)
