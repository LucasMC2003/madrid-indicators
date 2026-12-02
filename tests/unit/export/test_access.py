"""Region-wide node accessibility for the public marts (chunked 2SFCA / E2SFCA)."""

import numpy as np
import pytest

from engine.export.access import Supply, node_accessibility
from engine.indicators.two_step_fca import (
    E2SFCAParams,
    cost_matrix,
    enhanced_two_step_fca,
    two_step_fca,
    weighted_capacity,
)


def _supply(xy, cmun, beds, ownership=None, cls=None, params=None):
    params = params or E2SFCAParams()
    n = len(beds)
    ownership = ownership or ["public"] * n
    cls = cls or ["Hospitales Generales"] * n
    return Supply(
        facility_id=np.array([f"h{i}" for i in range(n)]),
        xy=np.asarray(xy, dtype=float),
        cmun=np.asarray(cmun),
        beds=np.asarray(beds, dtype=float),
        weighted=weighted_capacity(np.asarray(beds, dtype=float), ownership, cls, params),
    )


def test_chunked_scores_equal_the_reference_indicators():
    rng = np.random.default_rng(7)
    xy = rng.uniform(0, 8000, size=(40, 2))
    population = rng.integers(0, 50, size=40)
    supply = _supply(rng.uniform(0, 8000, size=(5, 2)), ["28001"] * 5, [100, 200, 50, 400, 80])
    params = E2SFCAParams()

    result = node_accessibility(xy, population, np.array(["28001"] * 40), supply, params, chunk=7)

    cost = cost_matrix(xy, supply.xy)
    _, two = two_step_fca(population, supply.beds, cost, params.d0_m)
    _, enhanced = enhanced_two_step_fca(population, supply.weighted, cost, params)
    np.testing.assert_allclose(result["two_sfca"], two)
    np.testing.assert_allclose(result["e2sfca"], enhanced)


def test_outside_share_is_the_e2sfca_fraction_from_other_municipalities():
    # one node at the origin, two hospitals at equal distance, same capacity: one inside, one outside
    supply = _supply([[1000, 0], [-1000, 0]], ["28001", "28002"], [100, 100])
    result = node_accessibility(np.array([[0.0, 0.0]]), np.array([10]), np.array(["28001"]), supply)
    assert result["outside_share"].iloc[0] == pytest.approx(0.5)


def test_nearest_hospital_and_unreachable_nodes():
    supply = _supply([[1000, 0], [5000, 0]], ["28001", "28001"], [100, 100])
    xy = np.array([[0.0, 0.0], [50_000.0, 0.0]])
    result = node_accessibility(xy, np.array([10, 10]), np.array(["28001", "28001"]), supply)
    assert result["nearest_id"].tolist() == ["h0", "h1"]
    assert result["nearest_m"].tolist() == [1000.0, 45_000.0]
    assert result["e2sfca"].iloc[1] == 0.0
    assert np.isnan(result["outside_share"].iloc[1])
