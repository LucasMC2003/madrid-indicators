"""Golden master for ``engine.models.schac2`` on Carabaña (INE 28035).

The engine port must reproduce the nodes the legacy SCHAC2 produced for the thesis
(``tests/fixtures/carabana/schac2/expected_legacy_nodes.csv``, frozen) with the legacy Carabaña
configuration of ``generate_carabana_schac2.py``.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine.models.base import ModelOutput, finalize_nodes
from engine.models.schac2 import SCHAC2Model, SCHAC2Params

FIXTURES = Path(__file__).parent.parent / "fixtures" / "carabana" / "schac2"

# Coordinates are in metres (EPSG:25830); 1e-6 relative tolerance is far below 1 m.
RTOL = 1e-6


def carabana_params() -> SCHAC2Params:
    """Legacy Carabaña configuration (``generate_carabana_schac2.py``) without export options."""
    return SCHAC2Params(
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


@pytest.fixture(scope="module")
def schac2_output(carabana_inputs) -> ModelOutput:
    return SCHAC2Model(carabana_params()).run(carabana_inputs)


def test_schac2_engine_reproduces_legacy_nodes(schac2_output: ModelOutput) -> None:
    expected = pd.read_csv(FIXTURES / "expected_legacy_nodes.csv")
    nodes = schac2_output.nodes
    assert len(nodes) == len(expected) == 5
    assert list(nodes["node_id"]) == [f"schac2-{i}" for i in expected["node_id"]]
    np.testing.assert_allclose(nodes.geometry.x, expected["centroid_x"], rtol=RTOL)
    np.testing.assert_allclose(nodes.geometry.y, expected["centroid_y"], rtol=RTOL)
    assert list(nodes["population"]) == list(expected["population"])
    assert list(nodes["land_use"]) == list(expected["land_use"])


def test_schac2_engine_reproduces_legacy_cluster_sizes(carabana_inputs, schac2_output) -> None:
    expected = pd.read_csv(FIXTURES / "expected_legacy_nodes.csv")
    populated = carabana_inputs.fine_nodes.loc[carabana_inputs.fine_nodes["population"] > 0, "node_id"]
    members = schac2_output.membership[schac2_output.membership["fine_node_id"].isin(populated)]
    sizes = members["node_id"].value_counts().reindex(schac2_output.nodes["node_id"])
    assert list(sizes) == list(expected["n_constituent_cells"])


def test_schac2_engine_conserves_population(carabana_inputs, schac2_output) -> None:
    nodes = finalize_nodes(carabana_inputs, schac2_output, run_id="r0")
    assert int(nodes["population"].sum()) == 1615


# Latest versioned expectation after the post-port fixes (legacy expectations stay frozen).
CURRENT_EXPECTED = FIXTURES / "expected_v2_density_norm_nodes.csv"


def test_schac2_engine_matches_current_expected(schac2_output: ModelOutput) -> None:
    expected = pd.read_csv(CURRENT_EXPECTED, dtype={"section_id": str})
    nodes = schac2_output.nodes
    assert list(nodes["node_id"]) == list(expected["node_id"])
    assert list(nodes["population"]) == list(expected["population"])
    assert list(nodes["land_use"]) == list(expected["land_use"])
    assert list(nodes["section_id"]) == list(expected["section_id"])
    np.testing.assert_allclose(nodes.geometry.x, expected["x"], rtol=RTOL)
    np.testing.assert_allclose(nodes.geometry.y, expected["y"], rtol=RTOL)
    np.testing.assert_allclose(nodes["area_m2"], expected["area_m2"], rtol=RTOL)
