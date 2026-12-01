"""Golden-master tests for the Carabaña (INE 28035) population models.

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
from pandas.testing import assert_frame_equal

from data_processing.models.kmeans_clustering.kmeans_model import KMeansConfig, KMeansModel
from data_processing.models.schac2.schac2_model import SCHAC2Config, SCHAC2Model

FIXTURES = Path(__file__).parent.parent / "fixtures" / "carabana"
DASYMETRIC_INPUT = FIXTURES / "dasymetric_nodes.csv"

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


def carabana_schac2_config() -> SCHAC2Config:
    return SCHAC2Config(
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
        export_formats=["csv", "geojson", "summary", "performance"],
        random_state=42,
    )


@pytest.fixture(scope="module")
def kmeans_output(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("kmeans")
    model = KMeansModel(carabana_kmeans_config())
    result = model.run_complete_model(str(DASYMETRIC_INPUT))
    model.export_results(result, str(out))
    return out


@pytest.fixture(scope="module")
def schac2_output(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("schac2")
    model = SCHAC2Model(carabana_schac2_config())
    result = model.run_complete_clustering(pd.read_csv(DASYMETRIC_INPUT))
    model.export_results(result, str(out))
    return out


def test_kmeans_reproduces_stored_centroids(kmeans_output: Path) -> None:
    expected = pd.read_csv(FIXTURES / "expected_kmeans_centroids.csv")
    actual = pd.read_csv(kmeans_output / "cluster_centroids.csv")
    assert_frame_equal(actual, expected, check_exact=False, rtol=RTOL)


def test_kmeans_reproduces_stored_cluster_assignment(kmeans_output: Path) -> None:
    expected = pd.read_csv(FIXTURES / "expected_kmeans_clusters.csv")
    actual = pd.read_csv(kmeans_output / "kmeans_clusters.csv")
    assert_frame_equal(actual, expected, check_exact=False, rtol=RTOL)


def test_schac2_reproduces_stored_nodes(schac2_output: Path) -> None:
    expected = pd.read_csv(FIXTURES / "expected_schac2_nodes.csv")
    actual = pd.read_csv(schac2_output / "schac2_population_nodes.csv")
    assert_frame_equal(actual, expected, check_exact=False, rtol=RTOL)


def test_kmeans_conserves_population(kmeans_output: Path) -> None:
    total_in = pd.read_csv(DASYMETRIC_INPUT)["population"].sum()
    centroids = pd.read_csv(kmeans_output / "cluster_centroids.csv")
    assert centroids["cluster_population"].sum() == total_in


def test_schac2_conserves_population(schac2_output: Path) -> None:
    total_in = pd.read_csv(DASYMETRIC_INPUT)["population"].sum()
    nodes = pd.read_csv(schac2_output / "schac2_population_nodes.csv")
    assert nodes["population"].sum() == total_in
