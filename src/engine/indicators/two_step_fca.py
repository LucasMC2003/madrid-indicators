"""Standard and enhanced 2SFCA (thesis §2.1.3, §4.4). Implemented in stage 2 S5.

Distances are Euclidean metres (ADR-0008); defaults reproduce the thesis implementation
(``d0_m = 3600``, ``beta_m = 1800``, ``k = 3``).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

Array = np.ndarray


@dataclass(frozen=True)
class E2SFCAParams:
    d0_m: float = 3600.0
    beta_m: float = 1800.0
    k: int = 3
    bed_weight: float = 1.0
    class_bonus_weight: float = 0.3
    ownership_factor: Mapping[str, float] = field(
        default_factory=lambda: {"public": 1.2, "private": 1.0, "mutual": 1.0}
    )
    class_bonus: Mapping[str, float] = field(
        default_factory=lambda: {
            "Hospitales Generales": 50.0,
            "Hospitales de salud mental y tratamiento de toxicomanías": 20.0,
            "default": 30.0,
        }
    )


def cost_matrix(demand_xy: Array, supply_xy: Array) -> Array:
    """Euclidean distances (m), shape ``(n_demand, n_supply)``."""
    raise NotImplementedError("stage 2 S5")


def two_step_fca(population: Array, capacity: Array, cost: Array, d0_m: float) -> tuple[Array, Array]:
    """Standard 2SFCA. Returns provider ratios ``R_j`` (n_supply,) and accessibility ``A_i`` (n_demand,)."""
    raise NotImplementedError("stage 2 S5")


def weighted_capacity(
    beds: Array, ownership: Sequence[str], hospital_class: Sequence[str], params: E2SFCAParams
) -> Array:
    """S*_j = f_t · (w_beds · beds + w_class · bonus(class)); unknown ownership factor = 1."""
    raise NotImplementedError("stage 2 S5")


def enhanced_two_step_fca(
    population: Array, capacity: Array, cost: Array, params: E2SFCAParams
) -> tuple[Array, Array]:
    """Enhanced 2SFCA: Gaussian decay W(d) = exp(-d²/2β²), catchment ``d0_m``, k nearest facilities.
    Returns ``R*_j`` (n_supply,) and ``A*_i`` (n_demand,)."""
    raise NotImplementedError("stage 2 S5")
