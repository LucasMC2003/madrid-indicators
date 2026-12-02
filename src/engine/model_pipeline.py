"""Stage 2 pipeline: population models and evaluations as assets keyed by ``run_id`` (ADR-0003, ADR-0007).

``run_models`` reads the stage 1 tables of one municipality, runs the dasymetric models and the models
that aggregate the fine dasymetric nodes, and writes ``population_nodes`` (+ ``allocation_report``,
``node_regions``, ``node_membership``). ``run_evaluations`` benchmarks the latest runs and writes
``evaluation_results`` and ``accessibility``. Every run is registered in ``model_runs``; its ``run_id``
hashes model, parameters, seed, code version and the stage 1 manifest id, so a rerun on the same inputs
rewrites the same partitions. Each call writes a manifest (``stage`` = ``models`` / ``evaluate``) with
the run ids and the demand coverage of the indicator benchmark.
"""

import json
import logging
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from engine.config import Settings
from engine.evaluation.holdout import section_holdout
from engine.evaluation.indicator_benchmark import (
    IndicatorRun,
    benchmark_indicators,
    holdout_results,
)
from engine.evaluation.model_benchmark import (
    BenchmarkParams,
    ModelResult,
    benchmark_models,
    poi_coordinates,
)
from engine.indicators.two_step_fca import E2SFCAParams
from engine.io import read_table, write_table
from engine.manifest import Manifest
from engine.models import base
from engine.models.base import ModelInputs, finalize_nodes, load_params
from engine.models.centroids import (
    GeometricCentroidModel,
    GeometricCentroidParams,
    WeightedCentroidModel,
    WeightedCentroidParams,
)
from engine.models.dasymetric import (
    DasymetricInputs,
    DwellingsParams,
    LanduseParams,
    run_dwellings,
    run_landuse,
)
from engine.models.kmeans import KMeansModel, KMeansParams
from engine.models.schac2 import SCHAC2Model, SCHAC2Params
from engine.runs import ModelRun, record_run
from engine.schemas import get_spec

logger = logging.getLogger(__name__)

CONFIG_DIR = base.CONFIG_DIR
FINE_DEFAULT = "dasymetric_landuse"
DASYMETRIC: dict[str, tuple[type, Callable]] = {
    "dasymetric_landuse": (LanduseParams, run_landuse),
    "dasymetric_dwellings": (DwellingsParams, run_dwellings),
}
AGGREGATED: dict[str, tuple[type, type]] = {
    "kmeans": (KMeansParams, KMeansModel),
    "schac2": (SCHAC2Params, SCHAC2Model),
    "centroid": (GeometricCentroidParams, GeometricCentroidModel),
    "weighted_centroid": (WeightedCentroidParams, WeightedCentroidModel),
}
MODELS = (*DASYMETRIC, *AGGREGATED)
EVALUATIONS = ("model_benchmark", "indicator_benchmark", "census_holdout")
NODE_INPUT_COLUMNS = ["node_id", "section_id", "land_use", "population", "area_m2", "geometry"]


class StageOneMissingError(FileNotFoundError):
    """No complete stage 1 manifest covers the municipality."""


# --- inputs ---------------------------------------------------------------------------------------


def stage_one_manifest(cmun: str, settings: Settings) -> str:
    """Id of the latest complete stage 1 (ingest) manifest that includes ``cmun``."""
    for path in sorted(settings.manifest_dir.glob("*.json"), reverse=True):
        try:
            document = json.loads(path.read_text())
        except (json.JSONDecodeError, UnicodeDecodeError):
            logger.warning("Ignoring unreadable manifest %s", path)
            continue
        if not isinstance(document, dict) or "run_id" not in document:
            continue  # hash cache
        if document.get("stage", "ingest") != "ingest" or document.get("status") != "complete":
            continue
        if cmun in document.get("cmuns", []):
            return str(document["run_id"])
    raise StageOneMissingError(
        f"no complete stage 1 manifest for {cmun}: run `engine ingest --muni {cmun}` first"
    )


def load_dasymetric_inputs(cmun: str, settings: Settings) -> DasymetricInputs:
    """Stage 1 tables of one municipality, as the dasymetric models expect them."""
    sections = read_table(get_spec("census_sections"), settings=settings)
    cat = read_table(get_spec("cadastral_parcels"), cmun=cmun, settings=settings)
    return DasymetricInputs(
        cmun=cmun,
        parcels=read_table(get_spec("parcels"), cmun=cmun, settings=settings),
        attributes=read_table(get_spec("parcel_attributes"), cmun=cmun, settings=settings),
        parcel_sections=read_table(get_spec("parcel_sections"), cmun=cmun, settings=settings),
        section_population=read_table(get_spec("section_population"), settings=settings),
        sections=sections[sections["cmun"] == cmun].reset_index(drop=True),
        cadastral_points=cat[["refcat", "x", "y"]],
    )


def boundary_of(cmun: str, settings: Settings):  # noqa: ANN201 - shapely geometry
    municipalities = read_table(get_spec("municipalities"), settings=settings)
    rows = municipalities[municipalities["cmun"] == cmun]
    if rows.empty:
        raise KeyError(f"municipality {cmun} not in the municipalities table")
    return rows.geometry.iloc[0]


def _params(params_cls: type, cmun: str, config_dir: Path | None) -> Any:
    directory = config_dir or CONFIG_DIR
    name = params_cls.__name__.removesuffix("Params").lower()
    return load_params(params_cls, path=directory / f"{name}.toml", cmun=cmun)


def _read_nodes(run_id: str, cmun: str, settings: Settings) -> gpd.GeoDataFrame:
    nodes = read_table(get_spec("population_nodes"), run_id=run_id, cmun=cmun, settings=settings)
    return nodes[NODE_INPUT_COLUMNS].reset_index(drop=True)


def _read_optional(table: str, run_id: str, cmun: str, settings: Settings) -> pd.DataFrame | None:
    try:
        return read_table(get_spec(table), run_id=run_id, cmun=cmun, settings=settings)
    except FileNotFoundError:
        return None


# --- models ---------------------------------------------------------------------------------------


def run_models(
    cmun: str,
    models: Sequence[str] = MODELS,
    fine: str = FINE_DEFAULT,
    settings: Settings | None = None,
    config_dir: Path | None = None,
    max_nodes: int | None = None,
) -> dict[str, str]:
    """Run ``models`` for ``cmun``; return ``{model: run_id}``. Aggregated models also run ``fine``.

    With ``max_nodes``, aggregated models are skipped (logged and reported in the manifest) when the fine run
    has more populated nodes than that: K-means and SCHAC2 do not scale to Madrid (plan stage 3, T0b).
    """
    settings = settings or Settings()
    unknown = sorted(set(models) - set(MODELS))
    if unknown:
        raise ValueError(f"unknown model {unknown}; known: {list(MODELS)}")
    _check_fine(fine)
    manifest_id = stage_one_manifest(cmun, settings)
    wanted = set(models) | ({fine} if set(models) & set(AGGREGATED) else set())
    manifest = Manifest(settings=settings, cmuns=[cmun], stage="models")
    runs: dict[str, str] = {}
    try:
        dasymetric_inputs = load_dasymetric_inputs(cmun, settings)
        for model in (m for m in DASYMETRIC if m in wanted):
            runs[model] = _run_dasymetric(model, dasymetric_inputs, manifest_id, manifest, config_dir)
        aggregated = [m for m in AGGREGATED if m in wanted]
        fine_nodes = _read_nodes(runs[fine], cmun, settings) if aggregated else None
        if aggregated and max_nodes is not None and int((fine_nodes["population"] > 0).sum()) > max_nodes:
            logger.warning("%s: %s skipped (more than %d populated fine nodes)", cmun, aggregated, max_nodes)
            manifest.reports["skipped"] = {cmun: aggregated}
            aggregated = []
        if aggregated:
            inputs = ModelInputs(
                cmun=cmun,
                fine_nodes=fine_nodes,
                sections=dasymetric_inputs.sections,
                boundary=boundary_of(cmun, settings),
                fine_run_id=runs[fine],
            )
            for model in aggregated:
                runs[model] = _run_aggregated(model, inputs, manifest_id, manifest, config_dir)
        manifest.status = "complete"
    except Exception as error:
        manifest.status, manifest.error = "failed", f"{type(error).__name__}: {error}"
        raise
    finally:
        manifest.reports["runs"] = {cmun: runs}
        _write_manifest(manifest)
    return runs


def _check_fine(fine: str) -> None:
    if fine not in DASYMETRIC:
        raise ValueError(f"the fine model must be one of {list(DASYMETRIC)}, not {fine!r}")


def _write_manifest(manifest: Manifest) -> None:
    """Write the manifest without masking an exception raised by the run itself."""
    try:
        manifest.write()
    except OSError:
        logger.exception("could not write the %s manifest", manifest.stage)


def _write(manifest: Manifest, frame: pd.DataFrame, table: str, cmun: str, run_id: str) -> None:
    spec = get_spec(table)
    path = write_table(frame, spec, cmun=cmun, run_id=run_id, settings=manifest.settings)
    manifest.add_table(spec, cmun, len(frame), path)


def _run_dasymetric(
    model: str, inputs: DasymetricInputs, manifest_id: str, manifest: Manifest, config_dir: Path | None
) -> str:
    params_cls, runner = DASYMETRIC[model]
    params = _params(params_cls, inputs.cmun, config_dir)
    run = ModelRun.create(model, asdict(params), None, manifest_id)
    logger.info("Running %s [%s] run %s", model, inputs.cmun, run.run_id)
    nodes, report = runner(inputs, params)
    _write(
        manifest,
        nodes.assign(run_id=run.run_id, cmun=inputs.cmun),
        "population_nodes",
        inputs.cmun,
        run.run_id,
    )
    _write(manifest, report.assign(run_id=run.run_id), "allocation_report", inputs.cmun, run.run_id)
    record_run(run, settings=manifest.settings)
    return run.run_id


def _run_aggregated(
    model: str, inputs: ModelInputs, manifest_id: str, manifest: Manifest, config_dir: Path | None
) -> str:
    params_cls, model_cls = AGGREGATED[model]
    params = _params(params_cls, inputs.cmun, config_dir)
    seed = getattr(params, "random_state", None)
    run = ModelRun.create(model, {"fine_run_id": inputs.fine_run_id, **asdict(params)}, seed, manifest_id)
    logger.info("Running %s [%s] run %s", model, inputs.cmun, run.run_id)
    output = model_cls(params).run(inputs)
    cmun, run_id = inputs.cmun, run.run_id
    _write(manifest, finalize_nodes(inputs, output, run_id), "population_nodes", cmun, run_id)
    if output.regions is not None:
        _write(manifest, output.regions.assign(run_id=run_id, cmun=cmun), "node_regions", cmun, run_id)
    if output.membership is not None:
        membership = output.membership.assign(run_id=run_id, fine_run_id=inputs.fine_run_id, cmun=cmun)
        _write(manifest, membership, "node_membership", cmun, run_id)
    record_run(run, settings=manifest.settings)
    return run_id


# --- run lookup -----------------------------------------------------------------------------------


def _registry(settings: Settings) -> pd.DataFrame:
    try:
        return read_table(get_spec("model_runs"), settings=settings)
    except FileNotFoundError:
        return pd.DataFrame(columns=["run_id", "model", "params_json", "created"])


def _runs_with_nodes(model: str, settings: Settings) -> list[tuple[str, str, dict]]:
    """(created, run_id, params) of every registered run of ``model``, newest first."""
    registry = _registry(settings)
    rows = registry[registry["model"] == model].sort_values(["created", "run_id"], ascending=False)
    return [(r.created, r.run_id, json.loads(r.params_json)) for r in rows.itertuples()]


def _has_nodes(run_id: str, cmun: str, settings: Settings) -> bool:
    spec = get_spec("population_nodes")
    return (
        settings.silver_dir / spec.name / f"run_id={run_id}" / f"cmun={cmun}" / "part-0.parquet"
    ).is_file()


def latest_runs(
    cmun: str, fine_run_id: str | None = None, settings: Settings | None = None
) -> dict[str, str]:
    """Latest run of every model with nodes for ``cmun``; aggregated runs on ``fine_run_id`` if given."""
    settings = settings or Settings()
    found: dict[str, str] = {}
    for model in MODELS:
        for _, run_id, params in _runs_with_nodes(model, settings):
            if fine_run_id and model in AGGREGATED and params.get("fine_run_id") != fine_run_id:
                continue
            if _has_nodes(run_id, cmun, settings):
                found[model] = run_id
                break
    return found


class _FineNodes(Mapping[str, gpd.GeoDataFrame]):
    """Nodes of the latest ``model`` run of every municipality that has one, loaded on access."""

    def __init__(self, model: str, exclude: str, settings: Settings) -> None:
        self._settings = settings
        self._runs: dict[str, str] = {}
        spec = get_spec("population_nodes")
        for _, run_id, _ in _runs_with_nodes(model, settings):
            for part in sorted((settings.silver_dir / spec.name / f"run_id={run_id}").glob("cmun=*")):
                cmun = part.name.removeprefix("cmun=")
                if cmun != exclude:
                    self._runs.setdefault(cmun, run_id)

    def __getitem__(self, cmun: str) -> gpd.GeoDataFrame:
        return _read_nodes(self._runs[cmun], cmun, self._settings)

    def __contains__(self, cmun: object) -> bool:
        return cmun in self._runs

    def __iter__(self) -> Iterator[str]:
        return iter(sorted(self._runs))

    def __len__(self) -> int:
        return len(self._runs)

    def run_ids(self, cmuns: Sequence[str]) -> dict[str, str]:
        return {c: self._runs[c] for c in cmuns if c in self._runs}


# --- evaluations ----------------------------------------------------------------------------------


def run_evaluations(
    cmun: str,
    evaluations: Sequence[str] = EVALUATIONS,
    fine: str = FINE_DEFAULT,
    settings: Settings | None = None,
    config_dir: Path | None = None,
) -> dict[str, str]:
    """Benchmark the latest model runs of ``cmun``; return ``{evaluation: run_id}``."""
    settings = settings or Settings()
    unknown = sorted(set(evaluations) - set(EVALUATIONS))
    if unknown:
        raise ValueError(f"unknown evaluation {unknown}; known: {list(EVALUATIONS)}")
    _check_fine(fine)
    manifest_id = stage_one_manifest(cmun, settings)
    fine_run = latest_runs(cmun, settings=settings).get(fine)
    if fine_run is None:
        raise ValueError(f"no {fine} run for {cmun}: run `engine model --muni {cmun}` first")
    runs = latest_runs(cmun, fine_run_id=fine_run, settings=settings)
    context = _EvaluationContext(cmun, fine, fine_run, runs, manifest_id, settings, config_dir)
    manifest = Manifest(settings=settings, cmuns=[cmun], stage="evaluate")
    done: dict[str, str] = {}
    try:
        for evaluation in (e for e in EVALUATIONS if e in evaluations):
            done[evaluation] = _EVALUATION_RUNNERS[evaluation](context, manifest)
        manifest.status = "complete"
    except Exception as error:
        manifest.status, manifest.error = "failed", f"{type(error).__name__}: {error}"
        raise
    finally:
        manifest.reports["runs"] = {cmun: done}
        manifest.reports["model_runs"] = {cmun: runs}
        _write_manifest(manifest)
    return done


class _EvaluationContext:
    def __init__(
        self,
        cmun: str,
        fine: str,
        fine_run: str,
        runs: dict[str, str],
        manifest_id: str,
        settings: Settings,
        config_dir: Path | None,
    ) -> None:
        self.cmun, self.fine, self.fine_run, self.runs = cmun, fine, fine_run, runs
        self.manifest_id, self.settings, self.config_dir = manifest_id, settings, config_dir
        self.models = {m: r for m, r in runs.items() if m != fine}

    def nodes(self, run_id: str) -> gpd.GeoDataFrame:
        return _read_nodes(run_id, self.cmun, self.settings)

    def regions(self, run_id: str) -> gpd.GeoDataFrame | None:
        return _read_optional("node_regions", run_id, self.cmun, self.settings)

    def membership(self, run_id: str) -> pd.DataFrame | None:
        return _read_optional("node_membership", run_id, self.cmun, self.settings)

    def params(self, params_cls: type) -> Any:
        return _params(params_cls, self.cmun, self.config_dir)

    def record(self, manifest: Manifest, name: str, params: dict[str, Any], rows: pd.DataFrame) -> str:
        run = ModelRun.create(
            name, {"cmun": self.cmun, "fine_run_id": self.fine_run, **params}, None, self.manifest_id
        )
        frame = rows.assign(run_id=run.run_id)
        spec = get_spec("evaluation_results")
        path = write_table(frame, spec, run_id=run.run_id, settings=self.settings)
        manifest.add_table(spec, self.cmun, len(frame), path)
        record_run(run, settings=self.settings)
        return run.run_id


def _model_benchmark(ctx: _EvaluationContext, manifest: Manifest) -> str:
    params = ctx.params(BenchmarkParams)
    facilities = read_table(get_spec("facilities"), settings=ctx.settings)
    fine = ModelResult(ctx.fine_run, ctx.nodes(ctx.fine_run), None)
    models = [ModelResult(r, ctx.nodes(r), ctx.regions(r)) for r in ctx.models.values()]
    rows = benchmark_models(
        ctx.cmun, boundary_of(ctx.cmun, ctx.settings), fine, models, poi_coordinates(facilities), params
    )
    return ctx.record(manifest, "model_benchmark", {"model_runs": ctx.models, **asdict(params)}, rows)


def _indicator_benchmark(ctx: _EvaluationContext, manifest: Manifest) -> str:
    params = ctx.params(E2SFCAParams)
    neighbours = _FineNodes(ctx.fine, exclude=ctx.cmun, settings=ctx.settings)
    fine = IndicatorRun(ctx.fine_run, ctx.nodes(ctx.fine_run), None)
    models = [
        IndicatorRun(r, ctx.nodes(r), _membership_frame(ctx.membership(r))) for r in ctx.models.values()
    ]
    result = benchmark_indicators(
        ctx.cmun,
        fine,
        models,
        neighbours,
        read_table(get_spec("municipalities"), settings=ctx.settings),
        read_table(get_spec("facilities"), settings=ctx.settings),
        params,
    )
    covered = list(result.covered)
    demand = neighbours.run_ids([c for c in covered if c != ctx.cmun])
    access_runs = {}
    for population_run, rows in result.accessibility.groupby("model_run_id", sort=True):
        run = ModelRun.create(
            "accessibility",
            {
                "population_run_id": population_run,
                "covered": covered,
                "demand_runs": demand,
                **asdict(params),
            },
            None,
            ctx.manifest_id,
        )
        frame = rows.drop(columns="model_run_id").assign(run_id=run.run_id)
        _write(manifest, frame, "accessibility", ctx.cmun, run.run_id)
        record_run(run, settings=ctx.settings)
        access_runs[population_run] = run.run_id
    manifest.reports.setdefault("demand_coverage", {})[ctx.cmun] = covered
    run_params = {
        "model_runs": ctx.models,
        "covered": covered,
        "demand_runs": demand,
        "accessibility_runs": access_runs,
    }
    return ctx.record(manifest, "indicator_benchmark", {**run_params, **asdict(params)}, result.results)


def _membership_frame(membership: pd.DataFrame | None) -> pd.DataFrame | None:
    return None if membership is None else membership[["fine_node_id", "node_id"]]


def _census_holdout(ctx: _EvaluationContext, manifest: Manifest) -> str:
    params = ctx.params(LanduseParams)
    holdout = section_holdout(load_dasymetric_inputs(ctx.cmun, ctx.settings), params)
    rows = holdout_results(holdout, model_run_id=ctx.fine_run)
    return ctx.record(manifest, "census_holdout", asdict(params), rows)


_EVALUATION_RUNNERS: dict[str, Callable[[_EvaluationContext, Manifest], str]] = {
    "model_benchmark": _model_benchmark,
    "indicator_benchmark": _indicator_benchmark,
    "census_holdout": _census_holdout,
}
