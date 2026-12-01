"""Census hold-out validation of dasymetric proxies (ADR-0006, label ``addition``).

For a municipality with at least two census sections, each section's population is predicted from the
municipal total (sum of its mapped sections) times the section's share of a proxy, and compared with the
Censo 2021 count. Proxies: ``dwellings`` (dwellings model), ``landuse`` (thesis land-use weight × parcel
area), and the baselines ``built_area`` (residential built area) and ``parcel_area``. Because the dwellings
dasymetric is exact at section level by construction, this validates the proxy one scale up, never the
model output itself. INE perturbs counts by multiples of 3, which is the noise floor.
"""

import pandas as pd

from engine.models.dasymetric import RESIDENTIAL, DasymetricInputs, LanduseParams

LABEL = "addition"


def section_holdout(inputs: DasymetricInputs, landuse: LanduseParams) -> pd.DataFrame:
    """Rows (cmun, proxy, metric, value, label) with ``wape``, ``mae``, ``sections`` and
    ``dwellings_per_resident``; empty for municipalities with fewer than two mapped sections."""
    census = inputs.section_population[
        inputs.section_population["section_id"].isin(inputs.sections["section_id"])
    ]
    census = census.set_index("section_id")["population"]
    if len(census) < 2:
        return pd.DataFrame(columns=["cmun", "proxy", "metric", "value", "label"])

    proxies = _section_proxies(inputs, landuse).reindex(census.index, fill_value=0.0)
    total = float(census.sum())
    dwellings_per_resident = float(inputs.attributes["dwellings"].sum()) / total if total else float("nan")
    rows = []
    for proxy, weights in proxies.items():
        predicted = total * weights / weights.sum() if weights.sum() > 0 else weights * 0.0
        error = (predicted - census).abs()
        rows += [
            (proxy, "wape", float(error.sum() / total)),
            (proxy, "mae", float(error.mean())),
            (proxy, "sections", float(len(census))),
            (proxy, "dwellings_per_resident", dwellings_per_resident),
        ]
    return pd.DataFrame(rows, columns=["proxy", "metric", "value"]).assign(cmun=inputs.cmun, label=LABEL)[
        ["cmun", "proxy", "metric", "value", "label"]
    ]


def _section_proxies(inputs: DasymetricInputs, landuse: LanduseParams) -> pd.DataFrame:
    attrs = inputs.attributes.set_index("refcat")
    pieces = inputs.parcel_sections.merge(inputs.parcels[["refcat", "area_m2"]], on="refcat")
    pieces = pieces.join(attrs[["dwellings", "residential_area_m2", "dominant_use"]], on="refcat")
    use = pieces["dominant_use"].where(pieces["dwellings"].fillna(0) == 0, RESIDENTIAL)
    weight = use.map(lambda u: landuse.weights.get(u, landuse.default_weight)).fillna(landuse.default_weight)
    share = pieces["overlap_share"]
    frame = pd.DataFrame(
        {
            "section_id": pieces["section_id"],
            "dwellings": pieces["dwellings"].fillna(0) * share,
            "landuse": weight * pieces["area_m2"] * share,
            "built_area": pieces["residential_area_m2"].fillna(0) * share,
            "parcel_area": pieces["area_m2"] * share,
        }
    )
    return frame.groupby("section_id").sum()
