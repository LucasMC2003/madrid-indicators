"""Standard and enhanced 2SFCA (thesis §2.1.3, §4.4), vectorized with numpy.

Distances are Euclidean metres (ADR-0008); defaults reproduce the thesis implementation
(``d0_m = 3600``, ``beta_m = 1800``, ``k = 3``).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

Array = np.ndarray


@dataclass(frozen=True)
class E2SFCAParams:
    """Enhanced 2SFCA parameters (distances in metres, ADR-0008)."""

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
    demand = np.asarray(demand_xy, dtype=float)
    supply = np.asarray(supply_xy, dtype=float)
    return np.linalg.norm(demand[:, None, :] - supply[None, :, :], axis=2)


def _safe_divide(numerator: Array, denominator: Array) -> Array:
    """Element-wise ratio that is 0 where the denominator is not positive."""
    result = np.zeros_like(numerator, dtype=float)
    np.divide(numerator, denominator, out=result, where=denominator > 0)
    return result


def two_step_fca(population: Array, capacity: Array, cost: Array, d0_m: float) -> tuple[Array, Array]:
    """Standard 2SFCA. Returns provider ratios ``R_j`` (n_supply,) and accessibility ``A_i`` (n_demand,).

    ``R_j = S_j / sum_{k: d_kj <= d0} P_k`` (0 for an empty catchment) and
    ``A_i = sum_{j: d_ij <= d0} R_j``.
    """
    within = np.asarray(cost) <= d0_m
    catchment_population = np.asarray(population, dtype=float) @ within
    ratios = _safe_divide(np.asarray(capacity, dtype=float), catchment_population)
    return ratios, within @ ratios


def weighted_capacity(
    beds: Array, ownership: Sequence[str], hospital_class: Sequence[str], params: E2SFCAParams
) -> Array:
    """S*_j = f_t · (w_beds · beds + w_class · bonus(class)); unknown ownership factor = 1."""
    default_bonus = params.class_bonus.get("default", 0.0)
    bonus = np.array([params.class_bonus.get(str(c), default_bonus) for c in hospital_class], dtype=float)
    factor = np.array([params.ownership_factor.get(str(o), 1.0) for o in ownership], dtype=float)
    return factor * (params.bed_weight * np.asarray(beds, dtype=float) + params.class_bonus_weight * bonus)


def _k_nearest_mask(cost: Array, k: int) -> Array:
    """Boolean ``(n_demand, n_supply)`` mask of the k nearest facilities (stable ties by index)."""
    k = min(max(k, 0), cost.shape[1])
    order = np.argsort(cost, axis=1, kind="stable")[:, :k]
    mask = np.zeros(cost.shape, dtype=bool)
    np.put_along_axis(mask, order, True, axis=1)
    return mask


def enhanced_two_step_fca(
    population: Array, capacity: Array, cost: Array, params: E2SFCAParams
) -> tuple[Array, Array]:
    """Enhanced 2SFCA: Gaussian decay W(d) = exp(-d²/2β²), catchment ``d0_m``, k nearest facilities.
    Returns ``R*_j`` (n_supply,) and ``A*_i`` (n_demand,).

    ``capacity`` is S*_j (see :func:`weighted_capacity`).
    ``R*_j = S*_j / sum_{k: d_kj <= d0} P_k W(d_kj)`` (0 for an empty catchment) and
    ``A*_i = sum_{j in S_k(i), d_ij <= d0} R*_j W(d_ij)``.
    """
    cost = np.asarray(cost, dtype=float)
    within = cost <= params.d0_m
    decay = np.exp(-(cost**2) / (2.0 * params.beta_m**2))
    weighted_population = np.asarray(population, dtype=float) @ (within * decay)
    ratios = _safe_divide(np.asarray(capacity, dtype=float), weighted_population)
    reachable = within & _k_nearest_mask(cost, params.k)
    return ratios, (reachable * decay) @ ratios
