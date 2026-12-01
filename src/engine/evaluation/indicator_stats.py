"""Indicator internal-consistency statistics (thesis §3.7.2). Implemented in stage 2 S7.

Each function returns plain floats in a dict; there is no aggregate "overall score".
"""

import numpy as np

Array = np.ndarray


def accuracy(reference: Array, estimate: Array) -> dict[str, float]:
    """``mae``, ``rmse``, ``r2`` of ``estimate`` against ``reference`` (same length, no NaN)."""
    raise NotImplementedError("stage 2 S7")


def ranking(reference: Array, estimate: Array) -> dict[str, float]:
    """``spearman``, ``kendall``, ``pairwise_agreement`` (share of concordant pairs, vectorized) and
    ``top_quartile_overlap``."""
    raise NotImplementedError("stage 2 S7")


def discrimination(values: Array) -> dict[str, float]:
    """``cv``, ``gini`` (values must be non-negative) and ``range_ratio`` (p90 / p10)."""
    raise NotImplementedError("stage 2 S7")
