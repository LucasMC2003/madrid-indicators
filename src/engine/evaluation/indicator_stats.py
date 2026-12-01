"""Indicator internal-consistency statistics (thesis §3.7.2).

Compares an indicator computed on a simplified node model (``estimate``) against the same indicator
on the fine dasymetric reference (``reference``): accuracy, ranking stability and discriminatory
power. Each function returns plain floats in a dict; there is no aggregate "overall score".
"""

import math

import numpy as np
from scipy import stats

Array = np.ndarray

MIN_VALUES = 2
TOP_FRACTION = 0.25
LOW_PERCENTILE = 10.0
HIGH_PERCENTILE = 90.0


def _as_vector(values: Array, name: str) -> Array:
    """Return ``values`` as a validated 1-D float array (at least 2 finite values)."""
    arr = np.asarray(values, dtype=float)
    if arr.ndim != 1:
        raise ValueError(f"{name} must be 1-D, got shape {arr.shape}")
    if arr.size < MIN_VALUES:
        raise ValueError(f"{name} needs at least {MIN_VALUES} values, got {arr.size}")
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} must contain only finite values (no NaN or inf)")
    return arr


def _as_pair(reference: Array, estimate: Array) -> tuple[Array, Array]:
    ref = _as_vector(reference, "reference")
    est = _as_vector(estimate, "estimate")
    if ref.size != est.size:
        raise ValueError(f"reference and estimate must have the same length: {ref.size} != {est.size}")
    return ref, est


def accuracy(reference: Array, estimate: Array) -> dict[str, float]:
    """``mae``, ``rmse``, ``r2`` of ``estimate`` against ``reference`` (same length, finite).

    ``r2 = 1 - SS_res / SS_tot`` with ``SS_tot`` around the reference mean; it is NaN when the
    reference is constant (``SS_tot == 0``) and can be negative when the estimate is worse than the
    reference mean.

    Raises:
        ValueError: On unequal lengths, fewer than 2 values, non-1-D or non-finite input.
    """
    ref, est = _as_pair(reference, estimate)
    err = est - ref
    ss_res = float(np.sum(err**2))
    ss_tot = float(np.sum((ref - ref.mean()) ** 2))
    return {
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(math.sqrt(ss_res / ref.size)),
        "r2": 1.0 - ss_res / ss_tot if ss_tot > 0 else math.nan,
    }


def _tie_pairs(values: Array) -> int:
    """Number of unordered pairs with equal value."""
    counts = np.unique(values, return_counts=True)[1].astype(np.int64)
    return int(np.sum(counts * (counts - 1) // 2))


def _joint_tie_pairs(ref: Array, est: Array) -> int:
    """Number of unordered pairs equal in both ``ref`` and ``est``."""
    pairs = np.column_stack([ref, est])
    counts = np.unique(pairs, axis=0, return_counts=True)[1].astype(np.int64)
    return int(np.sum(counts * (counts - 1) // 2))


def _pairwise_agreement(ref: Array, est: Array, tau_b: float) -> float:
    """Concordant pairs / pairs not tied in ``ref``, in O(n log n).

    Uses Kendall's tau-b identity ``tau_b = (C - D) / sqrt((n0 - n1)(n0 - n2))`` (``n0`` = all pairs,
    ``n1``/``n2`` = pairs tied in ref/est, ``n3`` = pairs tied in both) together with
    ``C + D = n0 - n1 - n2 + n3``; hence ``C = ((C + D) + (C - D)) / 2``. Pairs tied in the estimate
    but not in the reference stay in the denominator and are not concordant.
    """
    n = ref.size
    n0 = n * (n - 1) // 2
    n1, n2 = _tie_pairs(ref), _tie_pairs(est)
    untied_ref = n0 - n1
    if untied_ref == 0:
        return math.nan
    c_plus_d = n0 - n1 - n2 + _joint_tie_pairs(ref, est)
    # tau_b is NaN when the estimate is constant: then C = D = 0.
    c_minus_d = 0.0 if math.isnan(tau_b) else tau_b * math.sqrt(untied_ref * (n0 - n2))
    return round((c_plus_d + c_minus_d) / 2) / untied_ref


def _top_indices(values: Array, k: int) -> set[int]:
    """Indices of the ``k`` largest values; ties resolved in favour of the lower index."""
    return set(np.argsort(-values, kind="stable")[:k].tolist())


def ranking(reference: Array, estimate: Array) -> dict[str, float]:
    """``spearman``, ``kendall``, ``pairwise_agreement`` and ``top_quartile_overlap``.

    * ``spearman``: Spearman rank correlation (average ranks for ties); NaN if either side is constant.
    * ``kendall``: Kendall tau-b (tie-corrected); NaN if either side is constant.
    * ``pairwise_agreement``: concordant pairs / pairs not tied in the reference, in O(n log n) via the
      tau-b identity (see ``_pairwise_agreement``). Pairs tied only in the estimate count as not
      concordant. NaN when the reference is constant.
    * ``top_quartile_overlap``: ``|top(ref) ∩ top(est)| / k`` with ``k = ceil(0.25 n)`` (at least 1);
      the top set takes the largest values, breaking ties by lower index (stable, deterministic).

    Raises:
        ValueError: On unequal lengths, fewer than 2 values, non-1-D or non-finite input.
    """
    ref, est = _as_pair(reference, estimate)
    constant = np.ptp(ref) == 0 or np.ptp(est) == 0
    tau = math.nan if constant else float(stats.kendalltau(ref, est).statistic)
    rho = math.nan if constant else float(stats.spearmanr(ref, est).statistic)
    k = max(1, math.ceil(TOP_FRACTION * ref.size))
    overlap = len(_top_indices(ref, k) & _top_indices(est, k)) / k
    return {
        "spearman": rho,
        "kendall": tau,
        "pairwise_agreement": float(_pairwise_agreement(ref, est, tau)),
        "top_quartile_overlap": float(overlap),
    }


def _gini(values: Array) -> float:
    """Gini coefficient via sorted values: ``2 Σ i x_(i) / (n Σ x) - (n + 1) / n``; NaN if sum is 0."""
    total = float(values.sum())
    if total == 0:
        return math.nan
    n = values.size
    sorted_values = np.sort(values)
    weighted = float(np.sum(np.arange(1, n + 1) * sorted_values))
    return 2.0 * weighted / (n * total) - (n + 1) / n


def discrimination(values: Array) -> dict[str, float]:
    """``cv``, ``gini`` (values must be non-negative) and ``range_ratio`` (p90 / p10).

    * ``cv``: population standard deviation (``ddof=0``) / mean; NaN when the mean is 0.
    * ``gini``: 0 for a constant vector, ``(n - 1) / n`` for a single non-zero value; NaN when all
      values are 0.
    * ``range_ratio``: p90 / p10 with linear-interpolated percentiles; ``inf`` when p10 is 0 and p90
      is positive, NaN when both are 0.

    Raises:
        ValueError: On fewer than 2 values, non-1-D or non-finite input, or negative values.
    """
    arr = _as_vector(values, "values")
    if np.any(arr < 0):
        raise ValueError("values must be non-negative for the Gini coefficient (found negative values)")
    mean = float(arr.mean())
    low, high = np.percentile(arr, [LOW_PERCENTILE, HIGH_PERCENTILE])
    ratio = float(high / low) if low > 0 else math.inf if high > 0 else math.nan
    return {
        "cv": float(arr.std() / mean) if mean != 0 else math.nan,
        "gini": _gini(arr),
        "range_ratio": ratio,
    }
