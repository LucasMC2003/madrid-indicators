"""Cross-table checks. They never block a run: results go to the manifest for review."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class CheckResult:
    """Outcome of one cross-table check."""

    name: str
    ok: bool
    metrics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ok": self.ok, "metrics": self.metrics}


def section_vintage(
    section_population: pd.DataFrame,
    census_sections: pd.DataFrame,
    cmuns: Iterable[str] | None = None,
) -> CheckResult:
    """Census sections (Censo 2021 codes) that have no geometry in the 2024 boundaries.

    Held-out validation in stage 2 needs every evaluated section to have a geometry; a
    non-zero result means a 2021 ↔ 2024 section crosswalk is required for those municipalities.
    """
    pop = section_population
    if cmuns is not None:
        pop = pop[pop["cmun"].isin(set(cmuns))]
    missing = pop[~pop["section_id"].isin(set(census_sections["section_id"]))]
    total = int(pop["population"].sum())
    missing_population = int(missing["population"].sum())
    return CheckResult(
        name="section_vintage",
        ok=missing.empty,
        metrics={
            "sections_without_geometry": len(missing),
            "population_without_geometry": missing_population,
            "population_share_without_geometry": missing_population / total if total else 0.0,
            "by_cmun": missing.groupby("cmun").size().astype(int).to_dict(),
        },
    )


MIN_MATCH_SHARE = 0.95


def refcat_match(cmun: str, parcels: pd.DataFrame, cadastral_parcels: pd.DataFrame) -> CheckResult:
    """How well the cartography (SHP) and the urban CAT records join on ``refcat``."""
    urban = cadastral_parcels[cadastral_parcels["source"] == "U"]
    shp_in_cat = _share(parcels["refcat"].isin(set(urban["refcat"])))
    cat_with_geometry = _share(urban["refcat"].isin(set(parcels["refcat"])))
    return CheckResult(
        name=f"refcat_match:{cmun}",
        ok=shp_in_cat >= MIN_MATCH_SHARE,
        metrics={"shp_parcels_in_cat": shp_in_cat, "cat_urban_parcels_with_geometry": cat_with_geometry},
    )


def cat_point_in_parcel(cmun: str, parcels: pd.DataFrame, cadastral_parcels: pd.DataFrame) -> CheckResult:
    """Share of CAT coordinates (record 11) that fall inside the polygon with the same refcat."""
    import geopandas as gpd

    located = cadastral_parcels.dropna(subset=["x", "y"]).drop_duplicates("refcat")
    joined = located.merge(pd.DataFrame(parcels[["refcat", "geometry"]]), on="refcat")
    if joined.empty:
        return CheckResult(f"cat_point_in_parcel:{cmun}", ok=False, metrics={"share": 0.0, "compared": 0})
    points = gpd.GeoSeries(gpd.points_from_xy(joined["x"], joined["y"]), crs=parcels.crs)
    inside = points.within(gpd.GeoSeries(joined["geometry"].values, crs=parcels.crs), align=False)
    share = _share(inside)
    return CheckResult(
        f"cat_point_in_parcel:{cmun}",
        ok=share >= MIN_MATCH_SHARE,
        metrics={"share": share, "compared": len(joined)},
    )


def dwellings_with_geometry(cmun: str, parcel_attributes: pd.DataFrame, parcels: pd.DataFrame) -> CheckResult:
    """Share of dwellings (CAT record 15, use V) in parcels that have a polygon."""
    total = int(parcel_attributes["dwellings"].sum())
    located = int(
        parcel_attributes.loc[parcel_attributes["refcat"].isin(set(parcels["refcat"])), "dwellings"].sum()
    )
    share = located / total if total else 1.0
    return CheckResult(
        f"dwellings_with_geometry:{cmun}",
        ok=share >= MIN_MATCH_SHARE,
        metrics={"share": share, "dwellings": total, "dwellings_with_geometry": located},
    )


def parcel_section_coverage(cmun: str, parcels: pd.DataFrame, parcel_sections: pd.DataFrame) -> CheckResult:
    """Parcels that fall outside every census section (they cannot receive population)."""
    outside = sorted(set(parcels["refcat"]) - set(parcel_sections["refcat"]))
    return CheckResult(
        f"parcel_section_coverage:{cmun}",
        ok=not outside,
        metrics={"parcels_outside_sections": len(outside), "examples": outside[:10]},
    )


def facility_municipalities(facilities: pd.DataFrame, municipalities: pd.DataFrame) -> CheckResult:
    """Facilities whose ``cmun`` is not a known municipality."""
    unknown = sorted(set(facilities["cmun"]) - set(municipalities["cmun"]))
    return CheckResult("facility_municipalities", ok=not unknown, metrics={"unknown_cmuns": unknown})


def _share(mask: pd.Series) -> float:
    return float(mask.mean()) if len(mask) else 0.0
