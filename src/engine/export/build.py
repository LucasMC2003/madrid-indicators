"""Build the public marts from the silver tables (``engine export``; plan stage 3, T1b).

Demand is the fine thesis model (``dasymetric_landuse``) of every municipality in scope; supply is every
hospital with CNH beds. With a subset of municipalities the demand outside the subset is missing, so such
exports are marked ``scope = partial`` (fixtures, previews) and never published as the region.
"""

import json
import logging
from collections.abc import Sequence

import geopandas as gpd
import numpy as np
import pandas as pd

from engine.config import Settings
from engine.export.access import Supply, node_accessibility
from engine.export.artifacts import Marts
from engine.export.disclosure import cell_ids, suppress_cells
from engine.export.marts import (
    facilities_mart,
    municipalities_mart,
    sections_mart,
    supply_points,
    zbs_mart,
)
from engine.indicators.two_step_fca import E2SFCAParams, weighted_capacity
from engine.io import read_table
from engine.model_pipeline import FINE_DEFAULT, latest_runs
from engine.schemas import get_spec
from engine.sources._geo import read_vector, valid_polygons

logger = logging.getLogger(__name__)

FINE = FINE_DEFAULT
CENSUS_YEAR = 2021


def _region(name: str, settings: Settings) -> pd.DataFrame:
    return read_table(get_spec(name), settings=settings)


def _read_zbs(settings: Settings) -> gpd.GeoDataFrame:
    zones = read_vector(settings.raw(settings.sources.zbs))
    zones["geometry"] = valid_polygons(zones.geometry)
    zones["codigo_geo"] = zones["codigo_geo"].astype(str).str.zfill(3)
    return zones[["codigo_geo", "zona_basic", "pob_pad19", "geometry"]]


def _supply(facilities: gpd.GeoDataFrame, params: E2SFCAParams) -> Supply:
    hospitals = supply_points(facilities)
    beds = hospitals["capacity"].to_numpy(dtype=float)
    return Supply(
        facility_id=hospitals["facility_id"].to_numpy(),
        xy=np.column_stack([hospitals.geometry.x, hospitals.geometry.y]),
        cmun=hospitals["cmun"].to_numpy(),
        beds=beds,
        weighted=weighted_capacity(
            beds, hospitals["ownership"].tolist(), hospitals["subtype"].tolist(), params
        ),
    )


def _fine_nodes(cmuns: Sequence[str], settings: Settings) -> tuple[pd.DataFrame, dict[str, dict[str, str]]]:
    """Fine nodes (x, y, dwellings) of every municipality and its latest run of each model."""
    frames, runs = [], {}
    for cmun in cmuns:
        found = latest_runs(cmun, settings=settings)
        if FINE not in found:
            raise FileNotFoundError(f"{cmun}: no {FINE} run; run `engine model --muni {cmun} --model {FINE}`")
        runs[cmun] = found
        nodes = read_table(get_spec("population_nodes"), run_id=found[FINE], cmun=cmun, settings=settings)
        attributes = read_table(get_spec("parcel_attributes"), cmun=cmun, settings=settings)
        dwellings = nodes["node_id"].map(attributes.set_index("refcat")["dwellings"]).fillna(0).astype(int)
        frames.append(
            pd.DataFrame(
                {
                    "node_id": nodes["node_id"].to_numpy(),
                    "section_id": nodes["section_id"].to_numpy(),
                    "cmun": cmun,
                    "population": nodes["population"].to_numpy(),
                    "dwellings": dwellings.to_numpy(),
                    "x": nodes.geometry.x.to_numpy(),
                    "y": nodes.geometry.y.to_numpy(),
                }
            )
        )
    return pd.concat(frames, ignore_index=True), runs


def _scored(nodes: pd.DataFrame, facilities: gpd.GeoDataFrame, params: E2SFCAParams) -> pd.DataFrame:
    access = node_accessibility(
        nodes[["x", "y"]].to_numpy(),
        nodes["population"].to_numpy(),
        nodes["cmun"].to_numpy(),
        _supply(facilities, params),
        params,
    )
    return pd.concat([nodes.reset_index(drop=True), access], axis=1)


def model_section_scores(cmun: str, settings: Settings) -> pd.DataFrame:
    """Per-section E2SFCA of every model of the latest indicator benchmark of ``cmun`` (raw scores).

    Model node scores reach sections through ``node_membership`` (weighted by fine-node population) or,
    for parcel-level models without membership, through the model nodes' own section and population.
    """
    registry = _region("model_runs", settings)
    benchmarks = registry[registry["model"] == "indicator_benchmark"].sort_values(["created", "run_id"])
    params = [json.loads(p) for p in benchmarks["params_json"]]
    mine = [p for p in params if p.get("cmun") == cmun and p.get("accessibility_runs")]
    if not mine:
        return pd.DataFrame(columns=["section_id", "model", "e2sfca"])
    model_of = registry.set_index("run_id")["model"]
    rows = []
    for population_run, access_run in sorted(mine[-1]["accessibility_runs"].items()):
        access = read_table(get_spec("accessibility"), run_id=access_run, cmun=cmun, settings=settings)
        score = access[access["indicator"] == "e2sfca"].set_index("node_id")["score"]
        frame = _section_weights(population_run, cmun, settings)
        frame["score"] = frame["node_id"].map(score)
        frame = frame.dropna(subset=["score", "section_id"])
        frame = frame[frame["weight"] > 0]
        sums = frame.assign(ws=frame["weight"] * frame["score"]).groupby("section_id")[["ws", "weight"]].sum()
        for section_id, row in sums.iterrows():
            rows.append((section_id, model_of[population_run], row["ws"] / row["weight"]))
    return pd.DataFrame(rows, columns=["section_id", "model", "e2sfca"])


def _section_weights(run_id: str, cmun: str, settings: Settings) -> pd.DataFrame:
    """``node_id`` (model node), ``section_id`` and ``weight`` rows used to average one run per section."""
    nodes = read_table(get_spec("population_nodes"), run_id=run_id, cmun=cmun, settings=settings)
    try:
        membership = read_table(get_spec("node_membership"), run_id=run_id, cmun=cmun, settings=settings)
    except FileNotFoundError:
        return pd.DataFrame(
            {"node_id": nodes["node_id"], "section_id": nodes["section_id"], "weight": nodes["population"]}
        )
    fine_run = membership["fine_run_id"].iloc[0]
    fine = read_table(get_spec("population_nodes"), run_id=fine_run, cmun=cmun, settings=settings)
    fine = fine.set_index("node_id")
    return pd.DataFrame(
        {
            "node_id": membership["node_id"].to_numpy(),
            "section_id": membership["fine_node_id"].map(fine["section_id"]).to_numpy(),
            "weight": membership["fine_node_id"].map(fine["population"]).to_numpy(),
        }
    )


def build_marts(cmuns: Sequence[str] | None = None, settings: Settings | None = None) -> Marts:
    """Marts for ``cmuns`` (default: every municipality; scope ``region`` only if all have a fine run)."""
    settings = settings or Settings()
    params = E2SFCAParams()
    municipalities = _region("municipalities", settings)
    every = sorted(municipalities["cmun"])
    selected = sorted(set(cmuns)) if cmuns else every
    unknown = sorted(set(selected) - set(every))
    if unknown:
        raise KeyError(f"unknown municipalities: {', '.join(unknown)}")
    nodes, runs = _fine_nodes(selected, settings)
    scored = _scored(nodes, _region("facilities", settings), params)
    facilities = _region("facilities", settings)
    names = municipalities.set_index("cmun")["name"]
    municipalities = municipalities[municipalities["cmun"].isin(selected)]
    sections = _region("census_sections", settings)
    sections = sections[sections["cmun"].isin(selected)]
    census = _region("section_population", settings)
    census = census[census["year"] == CENSUS_YEAR]
    zones = _read_zbs(settings)
    zones = zones[zones.intersects(municipalities.geometry.union_all())]
    models = pd.concat([model_section_scores(c, settings) for c in selected], ignore_index=True)
    available = {c: sorted(m for m in found if m != FINE) for c, found in runs.items()}
    grid_nodes = scored.assign(cell_id=cell_ids(scored["x"], scored["y"]))
    zbs = zbs_mart(zones, scored)
    zbs = zbs[zbs["cmuns"].apply(bool)].reset_index(drop=True)
    return Marts(
        sections=sections_mart(sections, municipalities, census, scored, zones, facilities, models),
        zbs=zbs,
        municipalities=municipalities_mart(
            municipalities,
            _region("municipal_population", settings),
            scored,
            sections,
            facilities,
            available,
            border_m=params.d0_m,
        ),
        grid=suppress_cells(grid_nodes),
        facilities=facilities_mart(facilities, names),
        scope="region" if selected == every else "partial",
        runs={FINE: ",".join(sorted({found[FINE] for found in runs.values()}))},
    )
