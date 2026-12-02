"""Fact sheets per municipality and the search index, built from the public marts (contracts in
:mod:`engine.export.contracts`)."""

import geopandas as gpd
import numpy as np
import pandas as pd

from engine.export.contracts import (
    FactSheet,
    HospitalRef,
    NeighbourRef,
    SearchEntry,
    SearchIndex,
    SectionSummary,
    ZbsRef,
)

WGS84 = "EPSG:4326"
UTM = "EPSG:25830"
NEAREST_HOSPITALS = 5
MODEL_PREFIX = "e2sfca_"
BBOX_DECIMALS = 5


def _value(value: object) -> object:
    """Missing values (NaN, NA, None) as ``None``; numpy scalars as Python scalars."""
    if value is None or (not isinstance(value, list | str) and pd.isna(value)):
        return None
    return value.item() if isinstance(value, np.generic) else value


def _int(value: object) -> int | None:
    value = _value(value)
    return None if value is None else int(value)


def _float(value: object) -> float | None:
    value = _value(value)
    return None if value is None else float(value)


def section_label(section_id: str) -> str:
    """Human label of a census section: ``Distrito 01, sección 001``."""
    return f"Distrito {section_id[5:7]}, sección {section_id[7:10]}"


def model_columns(sections: pd.DataFrame) -> list[str]:
    return sorted(c for c in sections.columns if c.startswith(MODEL_PREFIX))


def _bboxes(frame: gpd.GeoDataFrame) -> list[tuple[float, float, float, float]]:
    bounds = frame.to_crs(WGS84).geometry.bounds.round(BBOX_DECIMALS)
    return [tuple(float(v) for v in row) for row in bounds.itertuples(index=False)]


def _section_summary(row: pd.Series, models: list[str]) -> SectionSummary:
    return SectionSummary(
        section_id=row["section_id"],
        label=section_label(row["section_id"]),
        population=_int(row["population"]),
        e2sfca=_float(row["e2sfca"]),
        two_sfca=_float(row["two_sfca"]),
        rank_region=_int(row["rank_region"]),
        rank_municipality=_int(row["rank_municipality"]),
        share_supply_outside_municipality=_float(row["share_supply_outside_municipality"]),
        zbs_code=_value(row["zbs_code"]),
        nearest_hospital_id=_value(row["nearest_hospital_id"]),
        nearest_hospital_m=_int(row["nearest_hospital_m"]),
        models={m.removeprefix(MODEL_PREFIX): _float(row[m]) for m in models},
    )


def _weighted_models(sections: pd.DataFrame, models: list[str]) -> dict[str, float | None]:
    weights = sections["population"].astype("Float64").fillna(0).astype(float)
    result: dict[str, float | None] = {}
    for column in models:
        values = sections[column].astype(float)
        mask = values.notna() & (weights > 0)
        total = weights[mask].sum()
        result[column.removeprefix(MODEL_PREFIX)] = (
            round(float((values[mask] * weights[mask]).sum() / total), 3) if total > 0 else None
        )
    return result


def _population_centroid(sections: gpd.GeoDataFrame, fallback: object) -> tuple[float, float]:
    points = sections.geometry.representative_point()
    weights = sections["population"].astype("Float64").fillna(0).astype(float).to_numpy()
    if weights.sum() <= 0:
        point = fallback.representative_point()
        return point.x, point.y
    return float(np.average(points.x, weights=weights)), float(np.average(points.y, weights=weights))


def _nearest_hospitals(xy: tuple[float, float], hospitals: gpd.GeoDataFrame) -> list[HospitalRef]:
    with_beds = hospitals[hospitals["beds"].notna()].to_crs(UTM)
    distance = np.hypot(with_beds.geometry.x - xy[0], with_beds.geometry.y - xy[1])
    order = with_beds.assign(distance=distance.to_numpy()).sort_values(["distance", "facility_id"])
    return [
        HospitalRef(
            facility_id=row.facility_id,
            name=row.name,
            cmun=row.cmun,
            municipality=row.municipality,
            beds=_int(row.beds),
            ownership=_value(row.ownership),
            hospital_class=_value(row.hospital_class),
            distance_m=int(round(row.distance)),
        )
        for row in order.head(NEAREST_HOSPITALS).itertuples()
    ]


def fact_sheets(
    version: str,
    municipalities: gpd.GeoDataFrame,
    sections: gpd.GeoDataFrame,
    zbs: gpd.GeoDataFrame,
    facilities: gpd.GeoDataFrame,
) -> dict[str, FactSheet]:
    """One :class:`FactSheet` per municipality of the mart, keyed by INE code."""
    models = model_columns(sections)
    names = municipalities.set_index("cmun")["name"]
    by_cmun = municipalities.set_index("cmun")
    n_ranked = int(municipalities["e2sfca"].notna().sum())
    bboxes = dict(zip(municipalities["cmun"], _bboxes(municipalities), strict=True))
    sheets: dict[str, FactSheet] = {}
    for cmun, muni in by_cmun.iterrows():
        own = sections[sections["cmun"] == cmun].sort_values("section_id")
        zones = zbs[zbs["cmuns"].apply(lambda c, code=cmun: code in c)].sort_values("zbs_code")
        sheets[cmun] = FactSheet(
            version=version,
            cmun=cmun,
            name=muni["name"],
            population_censo_2021=_int(muni["population_censo_2021"]),
            population_padron_2024=_int(muni["population_padron_2024"]),
            e2sfca=_float(muni["e2sfca"]),
            two_sfca=_float(muni["two_sfca"]),
            rank_region=_int(muni["rank_region"]),
            n_ranked=n_ranked,
            share_supply_outside_municipality=_float(muni["share_supply_outside_municipality"]),
            community_border=bool(muni["community_border"]),
            n_sections=int(muni["n_sections"]),
            n_hospitals=int(muni["n_hospitals"]),
            bbox=bboxes[cmun],
            models=_weighted_models(own, models),
            sections=[_section_summary(row, models) for _, row in own.iterrows()],
            zbs=[
                ZbsRef(
                    zbs_code=z["zbs_code"],
                    name=z["name"],
                    population_est=int(z["population_est"]),
                    e2sfca=_float(z["e2sfca"]),
                    rank_region=_int(z["rank_region"]),
                )
                for _, z in zones.iterrows()
            ],
            nearest_hospitals=_nearest_hospitals(_population_centroid(own, muni.geometry), facilities),
            neighbours=[
                NeighbourRef(
                    cmun=n,
                    name=str(names[n]),
                    e2sfca=_float(by_cmun.loc[n, "e2sfca"]),
                    rank_region=_int(by_cmun.loc[n, "rank_region"]),
                )
                for n in muni["neighbours"]
                if n in by_cmun.index
            ],
        )
    return sheets


def search_index(
    version: str,
    municipalities: gpd.GeoDataFrame,
    sections: gpd.GeoDataFrame,
    zbs: gpd.GeoDataFrame,
    facilities: gpd.GeoDataFrame,
) -> SearchIndex:
    """Entries for every municipality, section, ZBS and hospital with their WGS84 bounding boxes.

    Hospitals are points on the map; listing them here makes them selectable without a pointer (WCAG 2.1.1).
    """
    entries = [
        SearchEntry(kind="municipio", id=row.cmun, label=row.name, cmun=row.cmun, bbox=box)
        for row, box in zip(municipalities.itertuples(), _bboxes(municipalities), strict=True)
    ]
    entries += [
        SearchEntry(
            kind="seccion",
            id=row.section_id,
            label=f"{row.municipality} · {section_label(row.section_id)}",
            cmun=row.cmun,
            bbox=box,
        )
        for row, box in zip(sections.itertuples(), _bboxes(sections), strict=True)
    ]
    entries += [
        SearchEntry(kind="zbs", id=row.zbs_code, label=f"ZBS {row.name}", cmun=None, bbox=box)
        for row, box in zip(zbs.itertuples(), _bboxes(zbs), strict=True)
    ]
    entries += [
        SearchEntry(
            kind="hospital",
            id=row.facility_id,
            label=f"{row.name} · {row.municipality}",
            cmun=row.cmun,
            bbox=box,
        )
        for row, box in zip(facilities.itertuples(), _bboxes(facilities), strict=True)
    ]
    order = {"municipio": 0, "zbs": 1, "hospital": 2, "seccion": 3}
    return SearchIndex(version=version, entries=sorted(entries, key=lambda e: (order[e.kind], e.id)))
