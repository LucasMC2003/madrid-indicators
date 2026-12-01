"""Golden master for the legacy K-means on Carabaña (INE 28035).

They pin the outputs of K-means and SCHAC2 produced by the legacy code
(`results/results_Carabaña`, generated September 2025) so the restructuring
can proceed without silently changing results. See docs/REFACTOR_SPEC.md,
guarantees #1-#3.

Configurations are copied verbatim from the legacy scripts
`generate_carabana_kmeans.py` and `generate_carabana_schac2.py`.
"""

from pathlib import Path

import pandas as pd
import pytest
from data_processing.models.kmeans_clustering.kmeans_model import KMeansConfig, KMeansModel
from pandas.testing import assert_frame_equal

CARABANA = Path(__file__).parent.parent / "fixtures" / "carabana"
DASYMETRIC_INPUT = CARABANA / "dasymetric_nodes.csv"
FIXTURES = CARABANA / "kmeans"

# Coordinates are in metres (EPSG:25830); 1e-6 relative tolerance is far below 1 m.
RTOL = 1e-6


def carabana_kmeans_config() -> KMeansConfig:
    return KMeansConfig(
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
        export_formats=["csv", "geojson", "summary"],
        generate_voronoi_regions=True,
        voronoi_buffer_factor=0.1,
    )


@pytest.fixture(scope="module")
def kmeans_output(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("kmeans")
    model = KMeansModel(carabana_kmeans_config())
    result = model.run_complete_model(str(DASYMETRIC_INPUT))
    model.export_results(result, str(out))
    return out


def test_kmeans_reproduces_stored_centroids(kmeans_output: Path) -> None:
    expected = pd.read_csv(FIXTURES / "expected_legacy_centroids.csv")
    actual = pd.read_csv(kmeans_output / "cluster_centroids.csv")
    assert_frame_equal(actual, expected, check_exact=False, rtol=RTOL)


def test_kmeans_reproduces_stored_cluster_assignment(kmeans_output: Path) -> None:
    expected = pd.read_csv(FIXTURES / "expected_legacy_clusters.csv")
    actual = pd.read_csv(kmeans_output / "kmeans_clusters.csv")
    assert_frame_equal(actual, expected, check_exact=False, rtol=RTOL)


def test_kmeans_conserves_population(kmeans_output: Path) -> None:
    total_in = pd.read_csv(DASYMETRIC_INPUT)["population"].sum()
    centroids = pd.read_csv(kmeans_output / "cluster_centroids.csv")
    assert centroids["cluster_population"].sum() == total_in
