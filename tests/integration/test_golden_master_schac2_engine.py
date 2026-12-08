"""Golden master for ``engine.models.schac2`` on Carabaña (INE 28035).

The as-is port (commit 13a429a) reproduced ``expected_legacy_nodes.csv`` bitwise; that file stays
frozen and is still checked against the legacy code by ``test_golden_master_schac2.py``.

Author decision 2026-12-02: the legacy merge-phase filter (touching pre-clusters merge only when their
centroids are within ``max_search_distance``) is kept as the configurable ``merge_max_distance``,
defaulting to ``max_search_distance``. With the default the engine reproduces the legacy nodes after the
neutral fixes (a)-(c), ``expected_v3_incremental_nodes.csv``; with ``merge_max_distance = inf`` it is the
pure-contiguity variant of fix (d), ``expected_v4_contiguity_nodes.csv``.
"""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine.config import Settings
from engine.models.base import ModelOutput, finalize_nodes
from engine.models.schac2 import SCHAC2Model, SCHAC2Params

FIXTURES = Settings().data_dir / "fixtures-private" / "carabana" / "schac2"

pytestmark = [
    pytest.mark.private,
    pytest.mark.skipif(not FIXTURES.is_dir(), reason=f"private fixtures missing: {FIXTURES}"),
]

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


@pytest.fixture(scope="module")
def schac2_contiguity_output(carabana_inputs) -> ModelOutput:
    params = replace(carabana_params(), merge_max_distance=float("inf"))
    return SCHAC2Model(params).run(carabana_inputs)


def test_schac2_engine_conserves_population(carabana_inputs, schac2_output) -> None:
    nodes = finalize_nodes(carabana_inputs, schac2_output, run_id="r0")
    assert int(nodes["population"].sum()) == 1615


def assert_matches(output: ModelOutput, expected_file: Path) -> None:
    expected = pd.read_csv(expected_file, dtype={"section_id": str})
    nodes = output.nodes
    assert list(nodes["node_id"]) == list(expected["node_id"])
    assert list(nodes["population"]) == list(expected["population"])
    assert list(nodes["land_use"]) == list(expected["land_use"])
    assert list(nodes["section_id"]) == list(expected["section_id"])
    np.testing.assert_allclose(nodes.geometry.x, expected["x"], rtol=RTOL)
    np.testing.assert_allclose(nodes.geometry.y, expected["y"], rtol=RTOL)
    np.testing.assert_allclose(nodes["area_m2"], expected["area_m2"], rtol=RTOL)


def test_default_merge_filter_reproduces_the_thesis_nodes(schac2_output: ModelOutput) -> None:
    assert_matches(schac2_output, FIXTURES / "expected_v3_incremental_nodes.csv")
    legacy = pd.read_csv(FIXTURES / "expected_legacy_nodes.csv")
    assert sorted(schac2_output.nodes["population"]) == sorted(legacy["population"])


def test_disabled_merge_filter_is_pure_contiguity(schac2_contiguity_output: ModelOutput) -> None:
    assert_matches(schac2_contiguity_output, FIXTURES / "expected_v4_contiguity_nodes.csv")
    assert sorted(schac2_contiguity_output.nodes["population"]) == [1, 1, 6, 18, 1589]
