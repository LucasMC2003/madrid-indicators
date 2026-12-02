"""Pydantic models of the published JSON artifacts; their JSON Schemas are exported for the web types.

These are frozen contracts between ``engine export`` and the web (plan stage 3, T1b/T3): change them only
with a new data version and regenerated TypeScript types.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

VERSION_PATTERN = r"^[a-z0-9][a-z0-9-]*$"
BBox = Annotated[list[float], Field(min_length=4, max_length=4)]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Attribution(_Frozen):
    source: str
    text: str
    licence: str
    url: str | None = None


class ClassBreaks(_Frozen):
    """Fisher-Jenks classes: ``min`` and the upper bound of each class (k = len(upper))."""

    min: float
    upper: list[float]


class FileEntry(_Frozen):
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int = Field(ge=0)


class Manifest(_Frozen):
    """``manifest.json``: what a data version contains and where it comes from."""

    version: str = Field(pattern=VERSION_PATTERN)
    created: str
    engine_version: str
    scope: Literal["region", "partial"]
    municipalities: list[str]
    data_dates: dict[str, str]
    parameters: dict[str, float | int | str]
    disclosure: dict[str, float | int | str]
    runs: dict[str, str]
    attributions: list[Attribution]
    method_note: str
    class_breaks: dict[str, ClassBreaks]
    layers: dict[str, list[str]]
    files: list[FileEntry]


class SectionSummary(_Frozen):
    section_id: str
    label: str
    population: int | None
    e2sfca: float | None
    two_sfca: float | None
    rank_region: int | None
    rank_municipality: int | None
    share_supply_outside_municipality: float | None
    zbs_code: str | None
    nearest_hospital_id: str | None
    nearest_hospital_m: int | None
    models: dict[str, float | None]


class HospitalRef(_Frozen):
    facility_id: str
    name: str
    cmun: str
    municipality: str
    beds: int | None
    ownership: str | None
    hospital_class: str | None
    distance_m: int


class NeighbourRef(_Frozen):
    cmun: str
    name: str
    e2sfca: float | None
    rank_region: int | None


class ZbsRef(_Frozen):
    zbs_code: str
    name: str
    population_est: int
    e2sfca: float | None
    rank_region: int | None


class FactSheet(_Frozen):
    """``sheets/municipalities/<cmun>.json``: everything the printable municipality page shows."""

    version: str = Field(pattern=VERSION_PATTERN)
    cmun: str
    name: str
    population_censo_2021: int | None
    population_padron_2024: int | None
    e2sfca: float | None
    two_sfca: float | None
    rank_region: int | None
    n_ranked: int
    share_supply_outside_municipality: float | None
    community_border: bool
    n_sections: int
    n_hospitals: int
    bbox: BBox
    models: dict[str, float | None]
    sections: list[SectionSummary]
    zbs: list[ZbsRef]
    nearest_hospitals: list[HospitalRef]
    neighbours: list[NeighbourRef]


class SearchEntry(_Frozen):
    kind: Literal["municipio", "seccion", "zbs", "hospital"]
    id: str
    label: str
    cmun: str | None
    bbox: BBox


class SearchIndex(_Frozen):
    """``index/search.json``."""

    version: str = Field(pattern=VERSION_PATTERN)
    entries: list[SearchEntry]


SCHEMAS: dict[str, type[BaseModel]] = {
    "manifest": Manifest,
    "fact-sheet": FactSheet,
    "search-index": SearchIndex,
}
