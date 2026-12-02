"""Public marts of the web map (docs/DATA_PRODUCT.md, ADR-0009).

Every function takes already-computed frames (node scores from :mod:`engine.export.access`, boundaries,
census counts) and returns one mart. Indicators are published per 1,000 inhabitants; node scores are raw.
Node frames carry ``x``/``y`` in EPSG:25830 and never leave this module except as aggregates.
"""

import warnings

import geopandas as gpd
import numpy as np
import pandas as pd

from engine.export.disclosure import round_to_base

PER_THOUSAND = 1000.0
INDICATOR_DECIMALS = 3
NEIGHBOUR_TOLERANCE_M = 1.0
WGS84 = "EPSG:4326"
SHARED_COLUMNS = ("e2sfca", "two_sfca", "share_supply_outside_municipality")


# --- aggregation helpers ------------------------------------------------------------------------


def _aggregate(nodes: pd.DataFrame, key: str) -> pd.DataFrame:
    """Population-weighted indicators, outside share and population centroid per ``key``."""
    populated = nodes[nodes["population"] > 0].dropna(subset=[key])
    w = populated["population"].astype(float)
    e = populated["e2sfca"].astype(float)
    parts = pd.DataFrame(
        {
            key: populated[key].to_numpy(),
            "population": w.to_numpy(),
            "we": (w * e).to_numpy(),
            "wt": (w * populated["two_sfca"]).to_numpy(),
            "wes": (w * e * populated["outside_share"].fillna(0.0)).to_numpy(),
            "wx": (w * populated["x"]).to_numpy(),
            "wy": (w * populated["y"]).to_numpy(),
        }
    )
    sums = parts.groupby(key, sort=True).sum()
    out = pd.DataFrame(index=sums.index)
    out["model_population"] = sums["population"]
    out["e2sfca"] = (sums["we"] / sums["population"] * PER_THOUSAND).round(INDICATOR_DECIMALS)
    out["two_sfca"] = (sums["wt"] / sums["population"] * PER_THOUSAND).round(INDICATOR_DECIMALS)
    share = sums["wes"] / sums["we"].where(sums["we"] > 0)
    out["share_supply_outside_municipality"] = share.round(INDICATOR_DECIMALS)
    out["x"] = sums["wx"] / sums["population"]
    out["y"] = sums["wy"] / sums["population"]
    return out


def _rank(values: pd.Series) -> pd.Series:
    """1 = highest value; ties share the lowest rank; missing values stay missing."""
    return values.rank(ascending=False, method="min").astype("Int64")


def supply_points(facilities: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Hospitals that enter the indicators (CNH beds known)."""
    return facilities[(facilities["kind"] == "hospital") & facilities["capacity"].notna()]


def _nearest(points: pd.DataFrame, hospitals: gpd.GeoDataFrame) -> pd.DataFrame:
    """Nearest hospital id and straight-line distance (m, integer) from each ``x``/``y`` point."""
    ids = pd.Series(pd.NA, index=points.index, dtype="string")
    metres = pd.Series(pd.NA, index=points.index, dtype="Int64")
    valid = points[["x", "y"]].dropna()
    if not valid.empty and not hospitals.empty:
        hxy = np.column_stack([hospitals.geometry.x, hospitals.geometry.y])
        dist = np.linalg.norm(valid.to_numpy()[:, None, :] - hxy[None, :, :], axis=2)
        best = dist.argmin(axis=1)
        ids.loc[valid.index] = hospitals["facility_id"].to_numpy()[best]
        metres.loc[valid.index] = np.rint(dist[np.arange(len(best)), best]).astype(int)
    return pd.DataFrame({"nearest_hospital_id": ids, "nearest_hospital_m": metres})


def _largest_overlap(left: gpd.GeoDataFrame, key: str, right: gpd.GeoDataFrame, right_key: str) -> pd.Series:
    """For each ``left[key]``, the ``right[right_key]`` with the largest overlapping area."""
    pieces = gpd.overlay(
        left[[key, "geometry"]], right[[right_key, "geometry"]], how="intersection", keep_geom_type=True
    )
    pieces["area"] = pieces.geometry.area
    best = pieces.sort_values([key, "area", right_key], ascending=[True, False, True])
    return best.drop_duplicates(key).set_index(key)[right_key]


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else []


# --- marts ----------------------------------------------------------------------------------------


def sections_mart(
    sections: gpd.GeoDataFrame,
    municipalities: gpd.GeoDataFrame,
    census: pd.DataFrame,
    nodes: pd.DataFrame,
    zbs: gpd.GeoDataFrame,
    facilities: gpd.GeoDataFrame,
    model_scores: pd.DataFrame | None = None,
) -> gpd.GeoDataFrame:
    """Section mart with geometry (EPSG:25830); see DATA_PRODUCT.md for the fields.

    Args:
        model_scores: optional ``section_id``, ``model``, ``e2sfca`` (raw) rows → ``e2sfca_<model>`` columns.
    """
    mart = sections[["section_id", "cmun", "geometry"]].copy()
    mart["municipality"] = mart["cmun"].map(municipalities.set_index("cmun")["name"])
    zones = zbs.rename(columns={"codigo_geo": "zbs_code"})
    mart["zbs_code"] = mart["section_id"].map(_largest_overlap(mart, "section_id", zones, "zbs_code"))
    mart["population"] = mart["section_id"].map(census.set_index("section_id")["population"]).astype("Int64")
    agg = _aggregate(nodes, "section_id")
    for column in SHARED_COLUMNS:
        mart[column] = mart["section_id"].map(agg[column])
    mart["rank_region"] = _rank(mart["e2sfca"])
    mart["rank_municipality"] = mart.groupby("cmun")["e2sfca"].transform(_rank).astype("Int64")
    nearest = _nearest(agg[["x", "y"]], supply_points(facilities))
    mart["nearest_hospital_id"] = mart["section_id"].map(nearest["nearest_hospital_id"]).astype("string")
    mart["nearest_hospital_m"] = mart["section_id"].map(nearest["nearest_hospital_m"]).astype("Int64")
    if model_scores is not None and not model_scores.empty:
        wide = model_scores.pivot_table(index="section_id", columns="model", values="e2sfca", aggfunc="first")
        for model in sorted(wide.columns):
            values = (wide[model] * PER_THOUSAND).round(INDICATOR_DECIMALS)
            mart[f"e2sfca_{model}"] = mart["section_id"].map(values)
    return mart.sort_values("section_id").reset_index(drop=True)


def zbs_mart(zbs: gpd.GeoDataFrame, nodes: pd.DataFrame) -> gpd.GeoDataFrame:
    """ZBS mart with geometry: modelled population rounded to 5, indicators, covered municipalities."""
    zones = zbs.rename(
        columns={"codigo_geo": "zbs_code", "zona_basic": "name", "pob_pad19": "population_padron_2019"}
    )
    points = gpd.GeoDataFrame(nodes, geometry=gpd.points_from_xy(nodes["x"], nodes["y"]), crs=zbs.crs)
    joined = gpd.sjoin(points, zones[["zbs_code", "geometry"]], how="inner", predicate="within")
    agg = _aggregate(pd.DataFrame(joined.drop(columns="geometry")), "zbs_code")
    mart = zones[["zbs_code", "name", "population_padron_2019", "geometry"]].copy()
    cmuns = joined[joined["population"] > 0].groupby("zbs_code")["cmun"].agg(lambda s: sorted(set(s)))
    mart["cmuns"] = mart["zbs_code"].map(cmuns).apply(_as_list)
    mart["population_est"] = round_to_base(mart["zbs_code"].map(agg["model_population"]).fillna(0))
    for column in SHARED_COLUMNS:
        mart[column] = mart["zbs_code"].map(agg[column])
    mart["rank_region"] = _rank(mart["e2sfca"])
    return mart.sort_values("zbs_code").reset_index(drop=True)


def municipalities_mart(
    municipalities: gpd.GeoDataFrame,
    population: pd.DataFrame,
    nodes: pd.DataFrame,
    sections: gpd.GeoDataFrame,
    facilities: gpd.GeoDataFrame,
    models_available: dict[str, list[str]],
    border_m: float,
) -> gpd.GeoDataFrame:
    """Municipality mart with geometry: totals, indicators, neighbours and Community-border flag."""
    mart = municipalities[["cmun", "name", "geometry"]].copy()
    censo = population[(population["source"] == "censo") & (population["year"] == 2021)]
    padron = population[(population["source"] == "padron") & (population["year"] == 2024)]
    mart["population_censo_2021"] = mart["cmun"].map(censo.set_index("cmun")["population"]).astype("Int64")
    mart["population_padron_2024"] = mart["cmun"].map(padron.set_index("cmun")["population"]).astype("Int64")
    agg = _aggregate(nodes, "cmun")
    for column in SHARED_COLUMNS:
        mart[column] = mart["cmun"].map(agg[column])
    mart["rank_region"] = _rank(mart["e2sfca"])
    mart["n_sections"] = mart["cmun"].map(sections.groupby("cmun").size()).fillna(0).astype(int)
    hospitals = supply_points(facilities)
    mart["n_hospitals"] = mart["cmun"].map(hospitals.groupby("cmun").size()).fillna(0).astype(int)
    mart["neighbours"] = _neighbours(mart)
    region_edge = mart.geometry.union_all().boundary
    mart["community_border"] = mart.geometry.distance(region_edge) <= border_m
    mart["models_available"] = mart["cmun"].map(lambda c: sorted(models_available.get(c, [])))
    return mart.sort_values("cmun").reset_index(drop=True)


def _neighbours(municipalities: gpd.GeoDataFrame) -> pd.Series:
    grown = municipalities[["cmun", "geometry"]].copy()
    grown["geometry"] = grown.geometry.buffer(NEIGHBOUR_TOLERANCE_M)
    pairs = gpd.sjoin(grown, municipalities[["cmun", "geometry"]], predicate="intersects")
    pairs = pairs[pairs["cmun_left"] != pairs["cmun_right"]]
    lists = pairs.groupby("cmun_left")["cmun_right"].agg(lambda s: sorted(set(s)))
    return municipalities["cmun"].map(lists).apply(_as_list)


def facilities_mart(facilities: gpd.GeoDataFrame, names: pd.Series | None = None) -> gpd.GeoDataFrame:
    """Hospitals in WGS84 with CNH beds, ownership and class (``beds`` null when not in CNH).

    ``names`` maps INE codes to municipality names for the ``municipality`` column (default: the code).
    """
    hospitals = facilities[facilities["kind"] == "hospital"].sort_values("facility_id")
    columns = ["facility_id", "name", "cmun", "capacity", "ownership", "subtype", "n_services", "geometry"]
    mart = hospitals[columns].rename(columns={"capacity": "beds", "subtype": "hospital_class"})
    mart["beds"] = mart["beds"].round().astype("Int64")
    mart.insert(3, "municipality", mart["cmun"].map(names) if names is not None else mart["cmun"])
    mart["municipality"] = mart["municipality"].fillna(mart["cmun"])
    return mart.to_crs(WGS84).reset_index(drop=True)


def class_breaks(values: pd.Series, k: int = 5) -> dict[str, object]:
    """Fisher-Jenks upper bounds (``mapclassify``) of the non-missing values, rounded to 3 decimals."""
    import mapclassify

    clean = values.dropna().to_numpy(dtype=float)
    distinct = len(np.unique(clean))
    if distinct < k:
        raise ValueError(f"need at least {k} distinct values for {k} classes, got {distinct}")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # "Numba not installed": pure Python is fast enough
        classifier = mapclassify.FisherJenks(clean, k=k)
    return {
        "min": round(float(clean.min()), INDICATOR_DECIMALS),
        "upper": [round(float(b), INDICATOR_DECIMALS) for b in classifier.bins],
    }
