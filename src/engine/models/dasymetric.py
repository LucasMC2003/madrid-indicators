"""Dasymetric population models (ADR-0005). One node per parcel: ``node_id = refcat``.

* ``run_landuse`` — **thesis method** (§4.2, multiclass dasymetric): the census population of the
  municipality (sum of its sections) is spread over the parcels with a polygon in proportion to
  ``land-use weight × parcel area``. Land use of a parcel = ``V`` if it has any dwelling, otherwise its
  dominant use (CAT record 15 by built area). The legacy cascade that invented land uses is dropped.
* ``run_dwellings`` — **addition**: each census section's population is allocated to the parcels of the
  section in proportion to ``dwellings × overlap share``; *diseminados* (dwellings without polygon) use
  their CAT point. Fallbacks per section: residential built area, then parcel area. Sections without a
  2024 geometry stay unallocated.

Both use largest-remainder rounding (``apportion``), so allocated totals are exact.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

import geopandas as gpd
import pandas as pd

from engine.models._apportion import apportion

RESIDENTIAL = "V"
THESIS_LANDUSE_WEIGHTS = {
    "V": 10.0,
    "G": 3.0,
    "O": 2.0,
    "C": 1.5,
    "Y": 1.0,
    "E": 0.5,
    "R": 0.2,
    "P": 1.0,
    "I": 0.1,
    "J": 0.05,
    "A": 0.0,
    "K": 0.0,
    "T": 0.0,
    "M": 0.02,
    "B": 0.0,
    "Z": 0.0,
}  # fmt: skip  - legacy parcel_based_dasymetric._get_population_weight
NODE_COLUMNS = ["node_id", "section_id", "land_use", "population", "area_m2", "geometry"]


@dataclass(frozen=True)
class LanduseParams:
    weights: Mapping[str, float] = field(default_factory=lambda: dict(THESIS_LANDUSE_WEIGHTS))
    default_weight: float = 0.01


@dataclass(frozen=True)
class DwellingsParams:
    """No tunable parameters yet; kept for the common ``model_runs`` registry."""


@dataclass(frozen=True)
class DasymetricInputs:
    """Stage 1 tables of one municipality."""

    cmun: str
    parcels: gpd.GeoDataFrame  # refcat, area_m2, Polygon
    attributes: pd.DataFrame  # parcel_attributes: refcat, dwellings, residential_area_m2, dominant_use
    parcel_sections: pd.DataFrame  # refcat, section_id, overlap_share
    section_population: pd.DataFrame  # section_id, population (Censo 2021)
    sections: gpd.GeoDataFrame  # census_sections of the municipality
    cadastral_points: pd.DataFrame  # refcat, x, y (CAT record 11) for parcels without polygon


def run_landuse(inputs: DasymetricInputs, params: LanduseParams) -> tuple[gpd.GeoDataFrame, pd.DataFrame]:
    """Thesis land-use dasymetric. Returns (nodes, allocation report)."""
    parcels = inputs.parcels.merge(_land_use(inputs.attributes), on="refcat", how="left")
    weight = parcels["land_use"].map(lambda u: params.weights.get(u, params.default_weight))
    weight = weight.fillna(params.default_weight) * parcels["area_m2"]
    census = _census(inputs)
    total = int(census["population"].sum())
    parcels = parcels.assign(population=apportion(weight.tolist(), total))

    dominant = _dominant_section(inputs.parcel_sections)
    nodes = _nodes_from_parcels(parcels, dominant)
    allocated = nodes.groupby("section_id")["population"].sum()
    report = census.assign(
        allocated=census["section_id"].map(allocated).fillna(0).astype(int),
        method="landuse",
    )
    report["unallocated"] = 0
    report.loc[report.index[0], "unallocated"] = total - int(report["allocated"].sum())
    return nodes, _report_columns(report, inputs.cmun)


def run_dwellings(inputs: DasymetricInputs, params: DwellingsParams) -> tuple[gpd.GeoDataFrame, pd.DataFrame]:
    """Dwellings dasymetric constrained by section totals. Returns (nodes, allocation report)."""
    pieces = _pieces(inputs)
    census = _census(inputs)
    allocations, rows = [], []
    for section in census.itertuples():
        candidates = pieces[pieces["section_id"] == section.section_id]
        shares, method = _section_weights(candidates, section.section_id, set(inputs.sections["section_id"]))
        if shares is None:
            rows.append((section.section_id, section.population, 0, section.population, method))
            continue
        allocated = candidates.assign(population=apportion(shares.tolist(), int(section.population)))
        allocations.append(allocated)
        rows.append((section.section_id, section.population, section.population, 0, method))

    report = pd.DataFrame(
        rows, columns=["section_id", "census_population", "allocated", "unallocated", "method"]
    )
    nodes = _nodes_from_pieces(pd.concat(allocations, ignore_index=True), inputs) if allocations else _empty()
    return nodes, _report_columns(report, inputs.cmun)


def _land_use(attributes: pd.DataFrame) -> pd.DataFrame:
    use = attributes["dominant_use"].where(attributes["dwellings"] == 0, RESIDENTIAL)
    return pd.DataFrame({"refcat": attributes["refcat"], "land_use": use})


def _census(inputs: DasymetricInputs) -> pd.DataFrame:
    census = inputs.section_population[inputs.section_population["section_id"].str[:5] == inputs.cmun]
    return census[["section_id", "population"]].sort_values("section_id").reset_index(drop=True)


def _dominant_section(parcel_sections: pd.DataFrame) -> pd.Series:
    ordered = parcel_sections.sort_values(
        ["refcat", "overlap_share", "section_id"], ascending=[True, False, True]
    )
    return ordered.drop_duplicates("refcat").set_index("refcat")["section_id"]


def _pieces(inputs: DasymetricInputs) -> pd.DataFrame:
    """(refcat, section_id) pieces with their weights; diseminados as whole pieces at their CAT point."""
    attrs = inputs.attributes.set_index("refcat")
    polygon = inputs.parcel_sections.merge(inputs.parcels[["refcat", "area_m2"]], on="refcat")
    polygon = polygon.join(attrs[["dwellings", "residential_area_m2"]], on="refcat")
    polygon = polygon.fillna({"dwellings": 0, "residential_area_m2": 0.0})
    share = polygon["overlap_share"]
    polygon = polygon.assign(
        w_dwellings=polygon["dwellings"] * share,
        w_built=polygon["residential_area_m2"] * share,
        w_area=polygon["area_m2"] * share,
    )
    return pd.concat([polygon, _diseminado_pieces(inputs, attrs)], ignore_index=True)


def _diseminado_pieces(inputs: DasymetricInputs, attrs: pd.DataFrame) -> pd.DataFrame:
    housed = attrs[(attrs["dwellings"] > 0) & ~attrs.index.isin(inputs.parcels["refcat"])]
    points = inputs.cadastral_points.drop_duplicates("refcat").set_index("refcat").reindex(housed.index)
    points = points.dropna(subset=["x", "y"])
    if points.empty:
        return pd.DataFrame()
    located = gpd.GeoDataFrame(
        {"refcat": points.index},
        geometry=gpd.points_from_xy(points["x"], points["y"]),
        crs=inputs.sections.crs,
    ).sjoin(inputs.sections[["section_id", "geometry"]], predicate="within", how="inner")
    dwellings = housed.loc[located["refcat"], "dwellings"].to_numpy()
    built = housed.loc[located["refcat"], "residential_area_m2"].to_numpy()
    return pd.DataFrame(
        {
            "refcat": located["refcat"].to_numpy(),
            "section_id": located["section_id"].to_numpy(),
            "w_dwellings": dwellings,
            "w_built": built,
            "w_area": 0.0,
        }
    )


def _section_weights(
    candidates: pd.DataFrame, section_id: str, mapped: set[str]
) -> tuple[pd.Series | None, str]:
    if section_id not in mapped:
        return None, "no_geometry"
    for column, method in (
        ("w_dwellings", "dwellings"),
        ("w_built", "built_area"),
        ("w_area", "parcel_area"),
    ):
        if not candidates.empty and candidates[column].sum() > 0:
            return candidates[column], method
    return None, "no_parcels"


def _nodes_from_pieces(allocated: pd.DataFrame, inputs: DasymetricInputs) -> gpd.GeoDataFrame:
    ordered = allocated.sort_values(["refcat", "population", "section_id"], ascending=[True, False, True])
    dominant = ordered.drop_duplicates("refcat").set_index("refcat")["section_id"]
    population = allocated.groupby("refcat")["population"].sum()
    parcels = inputs.parcels.set_index("refcat")
    use = _land_use(inputs.attributes).set_index("refcat")["land_use"]
    points = inputs.cadastral_points.drop_duplicates("refcat").set_index("refcat")
    refcats = sorted(population[population > 0].index)
    geometry = [
        parcels.geometry[r].representative_point()
        if r in parcels.index
        else gpd.points_from_xy([points.loc[r, "x"]], [points.loc[r, "y"]])[0]
        for r in refcats
    ]
    return gpd.GeoDataFrame(
        {
            "node_id": refcats,
            "section_id": [dominant[r] for r in refcats],
            "land_use": [use.get(r) for r in refcats],
            "population": [int(population[r]) for r in refcats],
            "area_m2": [parcels["area_m2"].get(r, float("nan")) for r in refcats],
        },
        geometry=geometry,
        crs=inputs.sections.crs,
    )


def _nodes_from_parcels(parcels: gpd.GeoDataFrame, dominant: pd.Series) -> gpd.GeoDataFrame:
    populated = parcels[parcels["population"] > 0].sort_values("refcat")
    return gpd.GeoDataFrame(
        {
            "node_id": populated["refcat"].to_numpy(),
            "section_id": populated["refcat"].map(dominant).to_numpy(),
            "land_use": populated["land_use"].to_numpy(),
            "population": populated["population"].astype(int).to_numpy(),
            "area_m2": populated["area_m2"].to_numpy(),
        },
        geometry=populated.geometry.representative_point().to_numpy(),
        crs=parcels.crs,
    )


def _empty() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame({c: [] for c in NODE_COLUMNS[:-1]}, geometry=[], crs="EPSG:25830")


def _report_columns(report: pd.DataFrame, cmun: str) -> pd.DataFrame:
    return report.assign(cmun=cmun).rename(columns={"population": "census_population"})[
        ["cmun", "section_id", "census_population", "allocated", "unallocated", "method"]
    ]
