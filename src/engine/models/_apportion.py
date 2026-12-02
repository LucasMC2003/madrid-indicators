"""Integer apportionment of a population total across weighted units."""

import math
from collections.abc import Sequence


def apportion(weights: Sequence[float], total: int) -> list[int]:
    """Split ``total`` people into integers proportional to ``weights``.

    Uses the largest-remainder (Hamilton) method: every unit gets the floor of
    its exact share, and the people left over go to the largest remainders.
    The result always sums to ``total`` and each unit is within one person of
    its exact share. Zero weights receive nothing unless all weights are zero,
    in which case the total is spread uniformly.

    Args:
        weights: Non-negative weight per unit (e.g. land-use weight x area).
        total: Non-negative number of people to distribute.

    Returns:
        Integer population per unit, in the order of ``weights``.

    Raises:
        ValueError: If ``total`` or any weight is negative, or a weight is NaN.
    """
    if total < 0:
        raise ValueError(f"total must be non-negative, got {total}")
    if any(math.isnan(w) for w in weights):
        raise ValueError("weights must not be NaN (a missing area or proxy upstream)")
    if any(w < 0 for w in weights):
        raise ValueError("weights must be non-negative")
    if not weights:
        return []

    weight_sum = float(sum(weights))
    effective = list(weights) if weight_sum > 0 else [1.0] * len(weights)
    effective_sum = weight_sum if weight_sum > 0 else float(len(weights))

    exact = [w / effective_sum * total for w in effective]
    shares = [int(x) for x in exact]
    leftover = total - sum(shares)

    by_remainder = sorted(range(len(exact)), key=lambda i: exact[i] - shares[i], reverse=True)
    for i in by_remainder[:leftover]:
        shares[i] += 1
    return shares
