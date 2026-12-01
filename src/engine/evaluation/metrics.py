"""Surface comparison metrics, computed only inside the grid mask. Implemented in stage 2 S6."""

from engine.evaluation.surfaces import Surface


def mae(estimate: Surface, reference: Surface) -> float:
    """Mean absolute error over masked cells."""
    raise NotImplementedError("stage 2 S6")


def rmse(estimate: Surface, reference: Surface) -> float:
    """Root mean square error over masked cells."""
    raise NotImplementedError("stage 2 S6")


def ssim(estimate: Surface, reference: Surface, window: int = 7) -> float:
    """Structural similarity averaged over windows centred on masked cells; cells outside the mask
    never contribute (no NaN-as-zero edges)."""
    raise NotImplementedError("stage 2 S6")
