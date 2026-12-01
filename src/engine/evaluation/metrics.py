"""Surface comparison metrics, computed only inside the grid mask. Implemented in stage 2 S6."""

import numpy as np
from scipy.ndimage import binary_erosion
from skimage.metrics import structural_similarity

from engine.evaluation.surfaces import Surface


def _masked_pairs(estimate: Surface, reference: Surface) -> tuple[np.ndarray, np.ndarray]:
    """Values of both surfaces on the masked cells; the surfaces must share their grid."""
    a, b = estimate.grid, reference.grid
    same = (a.nx, a.ny, a.x0, a.y0, a.cell_m) == (b.nx, b.ny, b.x0, b.y0, b.cell_m)
    if not same or not np.array_equal(a.mask, b.mask):
        raise ValueError("surfaces must be defined on the same grid and mask")
    return estimate.values[a.mask], reference.values[a.mask]


def mae(estimate: Surface, reference: Surface) -> float:
    """Mean absolute error over masked cells."""
    x, y = _masked_pairs(estimate, reference)
    return float(np.mean(np.abs(x - y)))


def rmse(estimate: Surface, reference: Surface) -> float:
    """Root mean square error over masked cells."""
    x, y = _masked_pairs(estimate, reference)
    return float(np.sqrt(np.mean((x - y) ** 2)))


def ssim(estimate: Surface, reference: Surface, window: int = 7) -> float:
    """Structural similarity averaged over windows centred on masked cells; cells outside the mask
    never contribute (no NaN-as-zero edges).

    The SSIM map comes from ``skimage`` (uniform ``window`` x ``window`` windows) on copies whose cells
    outside the mask are zero-filled, and is averaged only over the cells whose whole window lies inside
    the mask (binary erosion of the mask), so the filler never enters a statistic. The dynamic range is
    that of the two surfaces together on the masked cells (1.0 when both are constant).
    """
    x, y = _masked_pairs(estimate, reference)
    mask = estimate.grid.mask
    valid = binary_erosion(mask, structure=np.ones((window, window), dtype=bool), border_value=0)
    if not valid.any():
        raise ValueError(f"no {window} x {window} window fits inside the mask")
    both = np.concatenate([x, y])
    data_range = float(both.max() - both.min()) or 1.0
    filled = [np.where(mask, s.values, 0.0) for s in (estimate, reference)]
    _, ssim_map = structural_similarity(
        filled[0], filled[1], win_size=window, data_range=data_range, full=True
    )
    return float(ssim_map[valid].mean())
