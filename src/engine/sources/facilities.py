"""Service facilities from Nomecalles (Comunidad de Madrid) plus curated hospital capacity.

* hospitals: ``hospital/hospital.shp`` (``ceduca_t/hospital`` is a duplicate and is ignored); five
  hospitals have no ``CODIGO``.
* health centres: ``centrossalud/centrosalud.shp`` (no ``CODIGO``; ``TIPOCENTRO`` is the subtype).
* pharmacies: ``farmacias/farmacias.shp`` (``CODIGO`` 03011 appears twice).
* schools: ``ceduca_t/educapu`` (public) and ``ceduca_t/educapr`` (private). ``educase`` holds
  coordination zones, not schools, and is excluded.
* hospital capacity, ownership and type: CNH 2025 (Ministerio de Sanidad) linked through the reviewed
  ``reference/hospital_cnh_crosswalk.csv``; number of services from the regional registry
  (see ``engine.sources.hospital_capacity``).

``facility_id`` is ``<kind>:<CODIGO>`` or, without a code, ``<kind>:<cmun>:<slug of the name>``.
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from engine.config import SourceLayout
from engine.sources import hospital_capacity
from engine.sources._geo import read_vector

PROVINCE = "28"


@dataclass(frozen=True)
class FacilitySources:
    hospitals: Path
    health_centres: Path
    pharmacies: Path
    public_schools: Path
    private_schools: Path
    hospital_cnh: Path
    health_registry: Path
    hospital_crosswalk: Path

    @classmethod
    def from_raw_dir(cls, raw_dir: Path, hospital_crosswalk: Path) -> "FacilitySources":
        raw_dir = Path(raw_dir)
        layout = SourceLayout()
        return cls(
            hospitals=raw_dir / "hospital" / "hospital.shp",
            health_centres=raw_dir / "centrossalud" / "centrosalud.shp",
            pharmacies=raw_dir / "farmacias" / "farmacias.shp",
            public_schools=raw_dir / "ceduca_t" / "educapu" / "educapu.shp",
            private_schools=raw_dir / "ceduca_t" / "educapr" / "educapr.shp",
            hospital_cnh=raw_dir / layout.hospital_cnh,
            health_registry=raw_dir / layout.health_registry,
            hospital_crosswalk=Path(hospital_crosswalk),
        )


def read_facilities(sources: FacilitySources) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    """``facilities`` table and a report of data-quality issues for the manifest."""
    layers = [
        _layer(sources.hospitals, "hospital"),
        _layer(sources.health_centres, "health_centre", subtype_column="TIPOCENTRO"),
        _layer(sources.pharmacies, "pharmacy"),
        _layer(sources.public_schools, "school", ownership="public"),
        _layer(sources.private_schools, "school", ownership="private"),
    ]
    combined = gpd.GeoDataFrame(pd.concat(layers, ignore_index=True), crs=layers[0].crs)

    duplicated = combined["facility_id"].duplicated()
    dropped = combined[duplicated].groupby("kind").size().astype(int).to_dict()
    combined = combined[~duplicated]

    table, capacity_report = _join_hospital_attributes(combined, sources)
    return table.reset_index(drop=True), {"duplicates_dropped": dropped, **capacity_report}


def _layer(
    path: Path, kind: str, *, subtype_column: str | None = None, ownership: str | None = None
) -> gpd.GeoDataFrame:
    raw = read_vector(path)
    cmun = PROVINCE + raw["CMUN"].astype(str).str.zfill(3)
    name = raw["DESCR"].astype(str).str.strip()
    code = raw["CODIGO"] if "CODIGO" in raw.columns else pd.Series(pd.NA, index=raw.index)
    ids = [
        f"{kind}:{c}" if isinstance(c, str) and c.strip() else f"{kind}:{m}:{_slug(n)}"
        for c, m, n in zip(code, cmun, name, strict=True)
    ]
    subtype = raw[subtype_column].astype(str) if subtype_column else pd.Series(None, index=raw.index)
    return gpd.GeoDataFrame(
        {
            "facility_id": ids,
            "kind": kind,
            "cmun": cmun,
            "name": name,
            "capacity": float("nan"),
            "ownership": ownership,
            "subtype": subtype,
            "n_services": pd.array([pd.NA] * len(raw), dtype="Int64"),
            "cnh_ccn": pd.array([pd.NA] * len(raw), dtype="string"),
        },
        geometry=raw.geometry,
        crs=raw.crs,
    )


def _join_hospital_attributes(
    facilities: gpd.GeoDataFrame, sources: FacilitySources
) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    crosswalk = pd.read_csv(sources.hospital_crosswalk, dtype=str)
    hospital_ids = set(facilities.loc[facilities["kind"] == "hospital", "facility_id"])
    attributes, report = hospital_capacity.hospital_attributes(
        crosswalk[crosswalk["facility_id"].isin(hospital_ids)],
        hospital_capacity.read_cnh(sources.hospital_cnh),
        hospital_capacity.read_registry(sources.health_registry),
    )
    enriched = facilities.drop(columns=["n_services", "cnh_ccn"]).merge(
        attributes, on="facility_id", how="left", suffixes=("", "_hospital")
    )
    for column in ("capacity", "ownership", "subtype"):
        enriched[column] = enriched[f"{column}_hospital"].combine_first(enriched[column])
    enriched = enriched.drop(columns=[f"{c}_hospital" for c in ("capacity", "ownership", "subtype")])
    is_hospital = enriched["kind"] == "hospital"
    report = {
        **report,
        "hospitals_without_capacity": sorted(
            enriched.loc[is_hospital & enriched["capacity"].isna(), "facility_id"]
        ),
        "crosswalk_rows_without_point": sorted(set(crosswalk["facility_id"]) - hospital_ids),
    }
    return gpd.GeoDataFrame(enriched, geometry="geometry", crs=facilities.crs), report


def _slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
