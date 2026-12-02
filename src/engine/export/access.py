"""Region-wide accessibility per population node for the public marts.

Same formulas as :mod:`engine.indicators.two_step_fca`, evaluated in chunks of demand nodes so that the whole
Community (hundreds of thousands of nodes) fits in memory, plus the share of each node's E2SFCA that comes
from hospitals in other municipalities and the nearest hospital.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from engine.indicators.two_step_fca import E2SFCAParams, cost_matrix, k_nearest_mask

Array = np.ndarray
DEFAULT_CHUNK = 20_000


@dataclass(frozen=True)
class Supply:
    """Hospitals that enter the indicators: ids, EPSG:25830 coordinates, municipality, beds and S*_j."""

    facility_id: Array
    xy: Array
    cmun: Array
    beds: Array
    weighted: Array


def _chunks(n: int, size: int) -> list[slice]:
    return [slice(start, min(start + size, n)) for start in range(0, n, max(size, 1))]


def _decay(cost: Array, beta_m: float) -> Array:
    return np.exp(-(cost**2) / (2.0 * beta_m**2))


def _ratios(
    xy: Array, population: Array, supply: Supply, params: E2SFCAParams, chunk: int
) -> tuple[Array, Array]:
    plain = np.zeros(len(supply.beds))
    weighted = np.zeros(len(supply.beds))
    for part in _chunks(len(xy), chunk):
        cost = cost_matrix(xy[part], supply.xy)
        within = cost <= params.d0_m
        plain += population[part] @ within
        weighted += population[part] @ (within * _decay(cost, params.beta_m))
    return _divide(supply.beds, plain), _divide(supply.weighted, weighted)


def _divide(numerator: Array, denominator: Array) -> Array:
    result = np.zeros_like(numerator, dtype=float)
    np.divide(numerator, denominator, out=result, where=denominator > 0)
    return result


def node_accessibility(
    xy: Array,
    population: Array,
    node_cmun: Array,
    supply: Supply,
    params: E2SFCAParams | None = None,
    chunk: int = DEFAULT_CHUNK,
) -> pd.DataFrame:
    """Scores per node: ``two_sfca``, ``e2sfca`` (raw, per inhabitant), ``outside_share``, ``nearest_id/_m``.

    ``outside_share`` is the fraction of the node's E2SFCA contributed by hospitals whose municipality differs
    from the node's (NaN when the node reaches no hospital).
    """
    params = params or E2SFCAParams()
    xy = np.asarray(xy, dtype=float)
    population = np.asarray(population, dtype=float)
    node_cmun = np.asarray(node_cmun)
    plain_ratio, weighted_ratio = _ratios(xy, population, supply, params, chunk)
    columns: dict[str, list[Array]] = {k: [] for k in ("two_sfca", "e2sfca", "outside", "nearest", "dist")}
    for part in _chunks(len(xy), chunk):
        cost = cost_matrix(xy[part], supply.xy)
        within = cost <= params.d0_m
        contribution = (
            (within & k_nearest_mask(cost, params.k)) * _decay(cost, params.beta_m) * weighted_ratio
        )
        outside = node_cmun[part][:, None] != supply.cmun[None, :]
        nearest = np.argmin(cost, axis=1)
        columns["two_sfca"].append(within @ plain_ratio)
        columns["e2sfca"].append(contribution.sum(axis=1))
        columns["outside"].append((contribution * outside).sum(axis=1))
        columns["nearest"].append(supply.facility_id[nearest])
        columns["dist"].append(cost[np.arange(len(nearest)), nearest])
    e2sfca = np.concatenate(columns["e2sfca"]) if len(xy) else np.zeros(0)
    outside = np.concatenate(columns["outside"]) if len(xy) else np.zeros(0)
    share = np.full(len(e2sfca), np.nan)
    np.divide(outside, e2sfca, out=share, where=e2sfca > 0)
    return pd.DataFrame(
        {
            "two_sfca": np.concatenate(columns["two_sfca"]) if len(xy) else np.zeros(0),
            "e2sfca": e2sfca,
            "outside_share": share,
            "nearest_id": np.concatenate(columns["nearest"]) if len(xy) else np.array([], dtype=str),
            "nearest_m": np.concatenate(columns["dist"]) if len(xy) else np.zeros(0),
        }
    )
