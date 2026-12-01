"""Stage 2 interfaces exist with the agreed names (S0). Implementations arrive in S5-S7."""

import inspect

import pytest

from engine.evaluation import indicator_stats, metrics, surfaces
from engine.indicators import proximity, two_step_fca

INTERFACES = {
    surfaces: ["make_grid", "idw", "adaptive_kde", "minmax", "proximity_to_accessibility"],
    metrics: ["mae", "rmse", "ssim"],
    proximity: ["mean_knn_distance"],
    two_step_fca: ["cost_matrix", "two_step_fca", "weighted_capacity", "enhanced_two_step_fca"],
    indicator_stats: ["accuracy", "ranking", "discrimination"],
}


@pytest.mark.parametrize(("module", "names"), INTERFACES.items(), ids=lambda m: getattr(m, "__name__", ""))
def test_interface_functions_exist(module, names) -> None:
    for name in names:
        assert inspect.isfunction(getattr(module, name)), f"{module.__name__}.{name}"
