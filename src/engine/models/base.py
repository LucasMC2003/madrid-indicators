"""Common interface of population models (stage 2, ADR-0007).

A model receives the fine-grained dasymetric nodes of one municipality and returns its own nodes
(thesis §4.2 *Node*: nucleus point + population), optionally their delimiting polygons and the
membership of every fine node. The lead pipeline adds ``run_id`` and writes the tables.
"""

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Protocol

import geopandas as gpd
import pandas as pd
from shapely.geometry.base import BaseGeometry

CONFIG_DIR = Path(__file__).resolve().parents[3] / "configs" / "models"
NODE_COLUMNS = ["node_id", "section_id", "land_use", "population", "area_m2", "geometry"]


class ParamsError(ValueError):
    """A model configuration file has unknown or invalid keys."""


@dataclass(frozen=True)
class ModelInputs:
    """Inputs of a model run for one municipality.

    ``fine_nodes`` has the ``population_nodes`` columns of the fine dasymetric run (``node_id``,
    ``population``, ``land_use``, ``section_id``, ``area_m2``, Point ``geometry``) without ``run_id``.
    """

    cmun: str
    fine_nodes: gpd.GeoDataFrame
    sections: gpd.GeoDataFrame
    boundary: BaseGeometry
    parcels: gpd.GeoDataFrame | None = None
    fine_run_id: str | None = None


@dataclass(frozen=True)
class ModelOutput:
    """Nodes (``NODE_COLUMNS``), optional regions (``node_id`` + Polygon) and membership
    (``fine_node_id`` → ``node_id``) produced by a model."""

    nodes: gpd.GeoDataFrame
    regions: gpd.GeoDataFrame | None
    membership: pd.DataFrame | None


class PopulationModel(Protocol):
    """A deterministic population model. ``params`` is a frozen dataclass."""

    name: str
    params: Any

    def run(self, inputs: ModelInputs) -> ModelOutput: ...


def load_params[P](params_cls: type[P], path: Path | None = None, cmun: str | None = None) -> P:
    """Build ``params_cls`` from a TOML file: top-level defaults, then ``[municipalities.<cmun>]``.

    Missing keys keep the dataclass defaults; lists become tuples; unknown keys raise ``ParamsError``.
    """
    path = path or CONFIG_DIR / f"{params_cls.__name__.removesuffix('Params').lower()}.toml"
    document = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    overrides = document.pop("municipalities", {})
    values = {**document, **(overrides.get(cmun, {}) if cmun else {})}
    allowed = {f.name for f in fields(params_cls)}  # type: ignore[arg-type]
    unknown = sorted(set(values) - allowed)
    if unknown:
        raise ParamsError(f"{path.name}: unknown parameters {unknown} for {params_cls.__name__}")
    return params_cls(**{k: tuple(v) if isinstance(v, list) else v for k, v in values.items()})


def population_gap(inputs: ModelInputs, output: ModelOutput) -> int:
    """Population of the output nodes minus the population of the fine nodes (0 = conserved)."""
    return int(output.nodes["population"].sum()) - int(inputs.fine_nodes["population"].sum())


def finalize_nodes(inputs: ModelInputs, output: ModelOutput, run_id: str) -> gpd.GeoDataFrame:
    """Check conservation and membership, then return nodes ready for ``population_nodes``."""
    gap = population_gap(inputs, output)
    if gap != 0:
        raise ValueError(f"model output does not conserve population (gap {gap:+d})")
    if output.membership is not None:
        missing = set(inputs.fine_nodes["node_id"]) - set(output.membership["fine_node_id"])
        if missing:
            raise ValueError(f"membership misses {len(missing)} fine nodes, e.g. {sorted(missing)[:3]}")
    nodes = output.nodes.copy()
    nodes["run_id"] = run_id
    nodes["cmun"] = inputs.cmun
    return nodes
