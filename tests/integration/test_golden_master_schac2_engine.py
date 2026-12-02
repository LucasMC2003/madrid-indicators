"""Golden master for ``engine.models.schac2`` on Carabaña (INE 28035).

The as-is port (commit 13a429a) reproduced ``expected_legacy_nodes.csv`` bitwise; that file stays
frozen and is still checked against the legacy code by ``test_golden_master_schac2.py``. Since the
contiguity fix (S3d) the engine is pinned to the latest versioned expectation; the delta to legacy
is recorded in the commit bodies and in ``test_schac2_engine_delta_to_legacy_is_the_recorded_one``.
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


def test_schac2_engine_conserves_population(carabana_inputs, schac2_output) -> None:
    nodes = finalize_nodes(carabana_inputs, schac2_output, run_id="r0")
    assert int(nodes["population"].sum()) == 1615


# Latest versioned expectation after the post-port fixes (legacy expectations stay frozen).
CURRENT_EXPECTED = FIXTURES / "expected_v4_contiguity_nodes.csv"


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


def test_schac2_engine_delta_to_legacy_is_the_recorded_one(schac2_output: ModelOutput) -> None:
    """S3d: the 129-person legacy node joins the main cluster; an I cell splits off the south node."""
    legacy = pd.read_csv(FIXTURES / "expected_legacy_nodes.csv")
    assert sorted(schac2_output.nodes["population"]) == [1, 1, 6, 18, 1589]
    assert sorted(legacy["population"]) == [1, 7, 18, 129, 1460]
