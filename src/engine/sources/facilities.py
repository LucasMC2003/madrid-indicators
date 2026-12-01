"""Service facilities from Nomecalles (Comunidad de Madrid) plus curated hospital capacity.

* hospitals: ``hospital/hospital.shp`` (``ceduca_t/hospital`` is a duplicate and is ignored); five
  hospitals have no ``CODIGO``.
* health centres: ``centrossalud/centrosalud.shp`` (no ``CODIGO``; ``TIPOCENTRO`` is the subtype).
* pharmacies: ``farmacias/farmacias.shp`` (``CODIGO`` 03011 appears twice).
* schools: ``ceduca_t/educapu`` (public) and ``ceduca_t/educapr`` (private). ``educase`` holds
  coordination zones, not schools, and is excluded.
* capacity: ``reference/hospitales_capacidad.csv``, curated by the author, joined by ``facility_id``.

``facility_id`` is ``<kind>:<CODIGO>`` or, without a code, ``<kind>:<cmun>:<slug of the name>``.
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from engine.sources._geo import read_vector

PROVINCE = "28"


@dataclass(frozen=True)
class FacilitySources:
    hospitals: Path
    health_centres: Path
    pharmacies: Path
    public_schools: Path
    private_schools: Path
    hospital_capacity: Path

    @classmethod
    def from_raw_dir(cls, raw_dir: Path, hospital_capacity: Path) -> "FacilitySources":
        raw_dir = Path(raw_dir)
        return cls(
            hospitals=raw_dir / "hospital" / "hospital.shp",
            health_centres=raw_dir / "centrossalud" / "centrosalud.shp",
            pharmacies=raw_dir / "farmacias" / "farmacias.shp",
            public_schools=raw_dir / "ceduca_t" / "educapu" / "educapu.shp",
            private_schools=raw_dir / "ceduca_t" / "educapr" / "educapr.shp",
            hospital_capacity=Path(hospital_capacity),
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

    table, capacity_report = _join_capacity(combined, pd.read_csv(sources.hospital_capacity))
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
        },
        geometry=raw.geometry,
        crs=raw.crs,
    )


def _join_capacity(
    facilities: gpd.GeoDataFrame, capacity: pd.DataFrame
) -> tuple[gpd.GeoDataFrame, dict[str, list[str]]]:
    curated = capacity.set_index("facility_id")
    is_hospital = facilities["kind"] == "hospital"
    ids = facilities["facility_id"]
    facilities = facilities.assign(
        capacity=facilities["capacity"].where(~is_hospital, ids.map(curated["N_Camas"])).astype(float),
        ownership=facilities["ownership"].where(~is_hospital, ids.map(curated["Titularidad"])),
        subtype=facilities["subtype"].where(~is_hospital, ids.map(curated["Tipo_Centro"])),
    )
    report = {
        "hospitals_without_capacity": sorted(
            facilities.loc[is_hospital & facilities["capacity"].isna(), "facility_id"]
        ),
        "curated_rows_without_point": sorted(set(curated.index) - set(ids)),
    }
    return facilities, report


def _slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
