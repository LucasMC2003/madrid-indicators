"""Unit tests of the K-means model (stage 2 S2)."""

import numpy as np

from engine.models.kmeans import KMeansModel, KMeansParams

SYNTHETIC_PARAMS = KMeansParams(k=2, min_population_threshold=1.0)


def _global_state() -> np.ndarray:
    return np.random.get_state()[1].copy()


def test_run_leaves_the_global_random_state_untouched(synthetic_inputs) -> None:
    np.random.seed(999)
    before = _global_state()

    KMeansModel(SYNTHETIC_PARAMS).run(synthetic_inputs)

    assert np.array_equal(_global_state(), before)


def test_run_ignores_the_global_random_seed(synthetic_inputs) -> None:
    np.random.seed(1)
    first = KMeansModel(SYNTHETIC_PARAMS).run(synthetic_inputs)
    np.random.seed(2)
    second = KMeansModel(SYNTHETIC_PARAMS).run(synthetic_inputs)

    assert first.membership.equals(second.membership)
    assert np.array_equal(first.nodes.geometry.x, second.nodes.geometry.x)
