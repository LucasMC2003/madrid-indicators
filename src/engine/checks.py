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
