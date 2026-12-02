"""Indicator benchmark (thesis §3.7.2; fixes CHANGELOG #5): 2SFCA and E2SFCA on model nodes against the
same indicators on the fine dasymetric nodes.

Demand rule (plan review C3). The target municipality's demand is the evaluated run's nodes (the fine
run for the reference). A hospital is *reachable* when it lies within ``d0_m`` of any target node of any
run. Every other municipality whose territory lies within ``d0_m`` of a reachable hospital is *needed*
and contributes its dasymetric nodes (those within ``d0_m`` of a reachable hospital: no other node can
change a target score). A needed municipality without dasymetric nodes raises
:class:`DemandCoverageError` with the list. Supply: every ``facilities`` row of kind ``hospital`` with a
capacity (beds; E2SFCA uses ``weighted_capacity`` with ownership and CNH class).

Scores of a model are mapped back to the fine nodes through its membership (each fine node takes its
node's score). A run without membership (parcel-level models) is scored at the fine node locations with
the run's provider ratios, which equals identity when its nodes are the fine nodes.

Statistics per indicator (label ``thesis``; "agreement with the fine-grained reference" in prose):
``accuracy`` and ``ranking`` on fine-node scores, ``ranking`` on population-weighted section means
(``<indicator>_section_<metric>``, when at least two sections), ``discrimination`` of every run's own
node scores.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pandas as pd

from engine.evaluation import indicator_stats
from engine.indicators.two_step_fca import (
    E2SFCAParams,
    cost_matrix,
    enhanced_two_step_fca,
    k_nearest_mask,
    two_step_fca,
    weighted_capacity,
)
from engine.spatial import coordinates, within_radius

EVALUATION = "indicator_benchmark"
HOLDOUT_EVALUATION = "census_holdout"
INDICATORS = ("2sfca", "e2sfca")
RESULT_COLUMNS = ["evaluation", "cmun", "model_run_id", "metric", "value", "label"]
ACCESS_COLUMNS = ["model_run_id", "node_id", "cmun", "indicator", "score"]
MIN_SECTIONS = 2
DISCRIMINATION = ("cv", "gini", "range_ratio")

Array = np.ndarray


class DemandCoverageError(ValueError):
    """A municipality needed for the demand has no dasymetric nodes."""

    def __init__(self, cmun: str, missing: Sequence[str]) -> None:
        self.missing = tuple(missing)
        super().__init__(
            f"indicator benchmark of {cmun} needs dasymetric nodes of {list(self.missing)} "
            "(their territory lies within d0 of a hospital reachable from the target); run them first"
        )


@dataclass(frozen=True)
class IndicatorRun:
    """Nodes of one population run in the target municipality and its membership (fine → node)."""

    run_id: str
    nodes: gpd.GeoDataFrame
    membership: pd.DataFrame | None = None


@dataclass(frozen=True)
class IndicatorBenchmark:
    accessibility: pd.DataFrame  # ACCESS_COLUMNS, target nodes of every run
    results: pd.DataFrame  # RESULT_COLUMNS (evaluation_results without run_id)
    covered: tuple[str, ...]  # municipalities whose demand was used, target included


@dataclass(frozen=True)
class _Supply:
    xy: Array
    beds: Array
    weighted: Array


@dataclass(frozen=True)
class _Scores:
    """Node scores and provider ratios of one run and indicator."""

    node: Array
    ratios: Array


def benchmark_indicators(
    cmun: str,
    fine: IndicatorRun,
    models: Sequence[IndicatorRun],
    neighbours: Mapping[str, gpd.GeoDataFrame],
    municipalities: gpd.GeoDataFrame,
    facilities: gpd.GeoDataFrame,
    params: E2SFCAParams | None = None,
) -> IndicatorBenchmark:
    """Both indicators on the fine run and every model run, with their agreement statistics."""
    params = params or E2SFCAParams()
    supply = _supply(facilities, params)
    runs = [fine, *models]
    reachable = _reachable(np.vstack([coordinates(r.nodes) for r in runs]), supply.xy, params.d0_m)
    covered = _needed(cmun, municipalities, supply.xy[reachable], params.d0_m)
    missing = [m for m in covered if m != cmun and m not in neighbours]
    if missing:
        raise DemandCoverageError(cmun, missing)
    outside = _outside_demand([neighbours[m] for m in covered if m != cmun], supply.xy[reachable], params)

    scored = {r.run_id: _score(r.nodes, outside, supply, params) for r in runs}
    fine_xy = coordinates(fine.nodes)
    rows: list[tuple] = []
    for indicator in INDICATORS:
        reference = scored[fine.run_id][indicator].node
        rows += _discrimination(cmun, fine.run_id, indicator, reference)
        for model in models:
            own = scored[model.run_id][indicator]
            mapped = _map_to_fine(model, own, fine, fine_xy, supply, indicator, params)
            rows += _agreement(cmun, model.run_id, indicator, reference, mapped, fine.nodes)
            rows += _discrimination(cmun, model.run_id, indicator, own.node)
    accessibility = pd.concat([_access_rows(cmun, r, scored[r.run_id]) for r in runs], ignore_index=True)
    return IndicatorBenchmark(accessibility, pd.DataFrame(rows, columns=RESULT_COLUMNS), tuple(covered))


def holdout_results(holdout: pd.DataFrame, model_run_id: str) -> pd.DataFrame:
    """Census hold-out rows (``evaluation.holdout``) as ``evaluation_results`` rows without ``run_id``."""
    return pd.DataFrame(
        {
            "evaluation": HOLDOUT_EVALUATION,
            "cmun": holdout["cmun"].to_numpy(),
            "model_run_id": model_run_id,
            "metric": (holdout["proxy"] + "_" + holdout["metric"]).to_numpy(),
            "value": holdout["value"].astype(float).to_numpy(),
            "label": holdout["label"].to_numpy(),
        },
        columns=RESULT_COLUMNS,
    )


# --- demand and supply ------------------------------------------------------------------------


def _supply(facilities: gpd.GeoDataFrame, params: E2SFCAParams) -> _Supply:
    hospitals = facilities[(facilities["kind"] == "hospital") & facilities["capacity"].notna()]
    hospitals = hospitals.sort_values("facility_id")
    if hospitals.empty:
        raise ValueError("no hospitals with capacity in the facilities table")
    beds = hospitals["capacity"].to_numpy(dtype=float)
    weighted = weighted_capacity(beds, hospitals["ownership"].tolist(), hospitals["subtype"].tolist(), params)
    return _Supply(xy=coordinates(hospitals), beds=beds, weighted=weighted)


def _reachable(target_xy: Array, supply_xy: Array, d0_m: float) -> Array:
    """Boolean mask of the hospitals within ``d0_m`` of any target node."""
    found = within_radius(supply_xy, target_xy, d0_m)
    return np.array([len(ix) > 0 for ix in found], dtype=bool)


def _needed(cmun: str, municipalities: gpd.GeoDataFrame, reachable_xy: Array, d0_m: float) -> list[str]:
    """Sorted municipalities (target included) whose territory is within ``d0_m`` of a reachable hospital."""
    needed = {cmun}
    if len(reachable_xy):
        hospitals = gpd.GeoSeries(gpd.points_from_xy(reachable_xy[:, 0], reachable_xy[:, 1]))
        zone = hospitals.buffer(d0_m).union_all()
        near = municipalities[municipalities.geometry.intersects(zone)]
        needed |= set(near["cmun"])
    return sorted(needed)


def _outside_demand(
    frames: list[gpd.GeoDataFrame], reachable_xy: Array, params: E2SFCAParams
) -> tuple[Array, Array]:
    """(xy, population) of the needed neighbours' nodes within ``d0_m`` of a reachable hospital."""
    if not frames or not len(reachable_xy):
        return np.empty((0, 2)), np.empty(0)
    xy = np.vstack([coordinates(f) for f in frames])
    population = np.concatenate([f["population"].to_numpy(dtype=float) for f in frames])
    near = np.array([len(ix) > 0 for ix in within_radius(xy, reachable_xy, params.d0_m)], dtype=bool)
    return xy[near], population[near]


# --- scores -----------------------------------------------------------------------------------


def _score(
    nodes: gpd.GeoDataFrame, outside: tuple[Array, Array], supply: _Supply, params: E2SFCAParams
) -> dict[str, _Scores]:
    """Scores of the run's nodes (target demand = nodes, plus the neighbours' demand)."""
    xy = np.vstack([coordinates(nodes), outside[0]])
    population = np.concatenate([nodes["population"].to_numpy(dtype=float), outside[1]])
    cost = cost_matrix(xy, supply.xy)
    n = len(nodes)
    ratios, access = two_step_fca(population, supply.beds, cost, params.d0_m)
    e_ratios, e_access = enhanced_two_step_fca(population, supply.weighted, cost, params)
    return {"2sfca": _Scores(access[:n], ratios), "e2sfca": _Scores(e_access[:n], e_ratios)}


def _access_at(xy: Array, ratios: Array, supply: _Supply, indicator: str, params: E2SFCAParams) -> Array:
    """Accessibility at arbitrary points given a run's provider ratios (same formulas as the indicators)."""
    cost = cost_matrix(xy, supply.xy)
    within = cost <= params.d0_m
    if indicator == "2sfca":
        return within @ ratios
    decay = np.exp(-(cost**2) / (2.0 * params.beta_m**2))
    return ((within & k_nearest_mask(cost, params.k)) * decay) @ ratios


def _map_to_fine(
    model: IndicatorRun,
    own: _Scores,
    fine: IndicatorRun,
    fine_xy: Array,
    supply: _Supply,
    indicator: str,
    params: E2SFCAParams,
) -> Array:
    if model.membership is None:
        return _access_at(fine_xy, own.ratios, supply, indicator, params)
    by_node = pd.Series(own.node, index=model.nodes["node_id"].to_numpy())
    node_of = model.membership.set_index("fine_node_id")["node_id"]
    mapped = fine.nodes["node_id"].map(node_of).map(by_node)
    if mapped.isna().any():
        missing = fine.nodes.loc[mapped.isna(), "node_id"].tolist()
        raise ValueError(f"run {model.run_id}: no score for fine nodes {missing[:3]} (membership incomplete)")
    return mapped.to_numpy(dtype=float)


def _access_rows(cmun: str, run: IndicatorRun, scores: dict[str, _Scores]) -> pd.DataFrame:
    return pd.concat(
        [
            pd.DataFrame(
                {
                    "model_run_id": run.run_id,
                    "node_id": run.nodes["node_id"].astype(str).to_numpy(),
                    "cmun": cmun,
                    "indicator": indicator,
                    "score": scores[indicator].node,
                }
            )
            for indicator in INDICATORS
        ],
        ignore_index=True,
    )[ACCESS_COLUMNS]


# --- statistics -------------------------------------------------------------------------------


def _rows(cmun: str, run_id: str, prefix: str, values: dict[str, float]) -> list[tuple]:
    return [(EVALUATION, cmun, run_id, f"{prefix}_{k}", float(v), "thesis") for k, v in values.items()]


def _agreement(
    cmun: str, run_id: str, indicator: str, reference: Array, estimate: Array, fine_nodes: gpd.GeoDataFrame
) -> list[tuple]:
    rows = _rows(cmun, run_id, indicator, indicator_stats.accuracy(reference, estimate))
    rows += _rows(cmun, run_id, indicator, indicator_stats.ranking(reference, estimate))
    sections = _section_means(fine_nodes, reference, estimate)
    if len(sections) >= MIN_SECTIONS:
        ranking = indicator_stats.ranking(sections["reference"], sections["estimate"])
        rows += _rows(cmun, run_id, f"{indicator}_section", ranking)
    return rows


def _section_means(fine_nodes: gpd.GeoDataFrame, reference: Array, estimate: Array) -> pd.DataFrame:
    """Population-weighted mean of both score vectors per census section (sections with people only)."""
    frame = pd.DataFrame(
        {
            "section_id": fine_nodes["section_id"].to_numpy(),
            "weight": fine_nodes["population"].to_numpy(dtype=float),
            "reference": reference,
            "estimate": estimate,
        }
    ).dropna(subset=["section_id"])
    frame = frame[frame["weight"] > 0]
    weighted = (
        frame[["reference", "estimate"]]
        .mul(frame["weight"], axis=0)
        .assign(section_id=frame["section_id"], weight=frame["weight"])
    )
    sums = weighted.groupby("section_id", sort=True).sum()
    return sums[["reference", "estimate"]].div(sums["weight"], axis=0)


def _discrimination(cmun: str, run_id: str, indicator: str, values: Array) -> list[tuple]:
    if len(values) < indicator_stats.MIN_VALUES:
        return [
            (EVALUATION, cmun, run_id, f"{indicator}_{k}", float("nan"), "thesis") for k in DISCRIMINATION
        ]
    return _rows(cmun, run_id, indicator, indicator_stats.discrimination(values))
