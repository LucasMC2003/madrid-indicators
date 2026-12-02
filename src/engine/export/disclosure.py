"""Statistical disclosure control of the published 250 m grid (ADR-0009).

Modelled population is aggregated to 250 m cells, rounded to 5 and banded. A cell is suppressed when it has
fewer than 10 estimated inhabitants or fewer than 3 dwellings (primary suppression). Complementary suppression
then makes sure that, within every census section and every municipality, the number of suppressed populated
cells is never exactly one while published cells remain: otherwise the published total minus the published
cells would reveal the suppressed cell.
"""

import numpy as np
import pandas as pd

CELL_SIZE_M = 250
ROUNDING_BASE = 5
MIN_POPULATION = 10
MIN_DWELLINGS = 3
BAND_EDGES = [10, 50, 100, 250, 500, 1000]
BAND_LABELS = ["10-49", "50-99", "100-249", "250-499", "500-999", "1000+"]
GROUP_KEYS = ("section_id", "cmun")


def cell_ids(x: pd.Series, y: pd.Series, size: int = CELL_SIZE_M) -> pd.Series:
    """``E<x>N<y>`` id of the cell containing each point (lower-left corner, EPSG:25830 metres)."""
    left = (np.floor(np.asarray(x, dtype=float) / size) * size).astype(np.int64)
    bottom = (np.floor(np.asarray(y, dtype=float) / size) * size).astype(np.int64)
    return pd.Series([f"E{a}N{b}" for a, b in zip(left, bottom, strict=True)], index=x.index)


def round_to_base(values: pd.Series, base: int = ROUNDING_BASE) -> pd.Series:
    """Round half up to the nearest multiple of ``base``."""
    return (np.floor(values.astype(float) / base + 0.5) * base).astype(np.int64)


def band(values: pd.Series) -> pd.Series:
    """Published band label of a rounded population (values below 10 are never published)."""
    bins = [*BAND_EDGES, np.inf]
    return pd.cut(values, bins=bins, labels=BAND_LABELS, right=False).astype(str)


def suppress_cells(nodes: pd.DataFrame) -> pd.DataFrame:
    """Aggregate nodes to cells and flag suppressions.

    Args:
        nodes: one row per (node or node part) with ``cell_id``, ``section_id``, ``cmun``, ``population``,
            ``dwellings``.

    Returns:
        One row per populated cell: ``cell_id``, ``cmun`` (municipality holding most of its population),
        ``population``, ``dwellings``, ``population_est`` (rounded), ``band``, ``suppressed``.
    """
    populated = nodes[nodes["population"] > 0]
    cells = populated.groupby("cell_id", sort=True)[["population", "dwellings"]].sum()
    by_muni = populated.groupby(["cell_id", "cmun"])["population"].sum().reset_index()
    majority = by_muni.sort_values(["cell_id", "population", "cmun"], ascending=[True, False, True])
    cells["cmun"] = majority.drop_duplicates("cell_id").set_index("cell_id")["cmun"]
    cells["suppressed"] = (cells["population"] < MIN_POPULATION) | (cells["dwellings"] < MIN_DWELLINGS)
    membership = populated[["cell_id", *GROUP_KEYS]].drop_duplicates()
    cells["suppressed"] = _complementary(cells, membership)
    cells["population_est"] = round_to_base(cells["population"])
    cells["band"] = band(cells["population_est"])
    return cells.reset_index()[
        ["cell_id", "cmun", "population", "dwellings", "population_est", "band", "suppressed"]
    ]


def _complementary(cells: pd.DataFrame, membership: pd.DataFrame) -> pd.Series:
    suppressed = cells["suppressed"].copy()
    changed = True
    while changed:
        changed = False
        for key in GROUP_KEYS:
            for _, group in membership.groupby(key, sort=True):
                ids = group["cell_id"].to_numpy()
                hidden = suppressed.loc[ids]
                if hidden.sum() != 1 or hidden.all():
                    continue
                published = cells.loc[ids[~hidden.to_numpy()]].sort_values("population", kind="stable")
                suppressed.loc[published.index[0]] = True
                changed = True
    return suppressed
