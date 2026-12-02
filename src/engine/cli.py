"""Command-line interface: ``engine --help``."""

import json
import logging
from typing import Annotated

import pyarrow.parquet as pq
import typer

from engine import __version__
from engine.config import DataDirError, Settings
from engine.manifest import Manifest
from engine.model_pipeline import EVALUATIONS, FINE_DEFAULT, MODELS, run_evaluations, run_models
from engine.pipeline import Context, run_ingest

app = typer.Typer(help="Geospatial indicator engine for the Community of Madrid.", no_args_is_help=True)


@app.callback()
def main(verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Debug logging.")] = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


@app.command()
def info() -> None:
    """Show version and data locations."""
    settings = Settings()
    typer.echo(f"engine {__version__}")
    typer.echo(f"data_dir   {settings.data_dir}")
    typer.echo(f"raw_dir    {settings.raw_dir} ({'ok' if settings.raw_dir.is_dir() else 'missing'})")
    typer.echo(f"silver_dir {settings.silver_dir}")


@app.command()
def ingest(
    muni: Annotated[
        list[str] | None, typer.Option("--muni", "-m", help="INE code, e.g. 28035. Repeatable.")
    ] = None,
    all_municipalities: Annotated[
        bool, typer.Option("--all", help="Every municipality with cadastre files.")
    ] = False,
) -> None:
    """Build the canonical tables (stage 1) for the selected municipalities."""
    settings = Settings()
    try:
        if all_municipalities:
            context = Context(settings=settings, manifest=Manifest(settings=settings, cmuns=[]))
            muni = sorted(set(context.cat_files["ine"]))
        if not muni:
            raise typer.BadParameter("pass --muni <INE code> (repeatable) or --all", param_hint="--muni")
        manifest_path = run_ingest(muni, settings=settings)
    except (KeyError, DataDirError, ValueError) as error:
        if isinstance(error, typer.BadParameter):
            raise
        message = error.args[0] if error.args else str(error)
        typer.echo(f"error: {message}", err=True)
        raise typer.Exit(code=1) from error

    manifest = json.loads(manifest_path.read_text())
    attention = [c["name"] for c in manifest["checks"] if not c["ok"]]
    typer.echo(f"{len(manifest['tables'])} tables written in {manifest['duration_s']} s")
    typer.echo(f"manifest {manifest_path}")
    if attention:
        typer.echo("checks needing attention: " + ", ".join(attention))


@app.command()
def tables() -> None:
    """List canonical tables, partitions and row counts."""
    settings = Settings()
    for path in sorted(settings.silver_dir.glob("*/*/part-0.parquet")):
        rows = pq.read_metadata(path).num_rows
        typer.echo(f"{path.parent.parent.name:<22} {path.parent.name:<12} {rows:>10}")


def _fail(error: Exception) -> typer.Exit:
    message = error.args[0] if error.args else str(error)
    typer.echo(f"error: {message}", err=True)
    return typer.Exit(code=1)


@app.command()
def model(
    muni: Annotated[
        list[str] | None, typer.Option("--muni", "-m", help="INE code, e.g. 28035. Repeatable.")
    ] = None,
    all_municipalities: Annotated[
        bool, typer.Option("--all", help="Every municipality with stage 1 tables.")
    ] = False,
    model_names: Annotated[
        list[str] | None, typer.Option("--model", help=f"Repeatable; default all of {', '.join(MODELS)}.")
    ] = None,
    fine: Annotated[
        str, typer.Option(help="Dasymetric model that the aggregated models start from.")
    ] = FINE_DEFAULT,
    max_nodes: Annotated[
        int | None, typer.Option(help="Skip aggregated models above this many populated fine nodes.")
    ] = None,
) -> None:
    """Run population models (stage 2) for municipalities and register their runs."""
    settings = Settings()
    if all_municipalities:
        muni = sorted(p.name.removeprefix("cmun=") for p in (settings.silver_dir / "parcels").glob("cmun=*"))
    if not muni:
        raise typer.BadParameter("pass --muni <INE code> (repeatable) or --all", param_hint="--muni")
    failed = []
    for cmun in muni:
        try:
            runs = run_models(cmun, model_names or MODELS, fine=fine, settings=settings, max_nodes=max_nodes)
        except (KeyError, FileNotFoundError, ValueError) as error:
            if len(muni) == 1:
                raise _fail(error) from error
            typer.echo(f"{cmun} error: {error}", err=True)
            failed.append(cmun)
            continue
        for name, run_id in runs.items():
            typer.echo(f"{cmun} {name:<22} {run_id}")
    if failed:
        typer.echo(f"failed: {', '.join(failed)}", err=True)
        raise typer.Exit(code=1)


@app.command()
def evaluate(
    muni: Annotated[str, typer.Option("--muni", "-m", help="INE code, e.g. 28035.")],
    evaluation: Annotated[
        list[str] | None,
        typer.Option("--evaluation", help=f"Repeatable; default all of {', '.join(EVALUATIONS)}."),
    ] = None,
    fine: Annotated[str, typer.Option(help="Dasymetric model used as the fine reference.")] = FINE_DEFAULT,
) -> None:
    """Benchmark the latest model runs of one municipality (thesis benchmarks and additions)."""
    try:
        done = run_evaluations(muni, evaluation or EVALUATIONS, fine=fine)
    except (KeyError, FileNotFoundError, ValueError) as error:
        raise _fail(error) from error
    for name, run_id in done.items():
        typer.echo(f"{name:<22} {run_id}")


@app.command()
def runs() -> None:
    """List registered model, indicator and evaluation runs (oldest first)."""
    from engine.io import read_table
    from engine.schemas import get_spec

    try:
        registry = read_table(get_spec("model_runs"), settings=Settings())
    except FileNotFoundError:
        typer.echo("no runs yet (engine model --muni <INE code>)")
        return
    for row in registry.sort_values(["created", "run_id"]).itertuples():
        typer.echo(f"{row.run_id}  {row.model:<22} {row.created}")


@app.command("export")
def export_version(
    version: Annotated[str, typer.Option(help="Data version label, e.g. 20261202-<run_id> (immutable).")],
    muni: Annotated[
        list[str] | None, typer.Option("--muni", "-m", help="Subset (scope 'partial'); default the region.")
    ] = None,
    tiles: Annotated[bool, typer.Option(help="Build the PMTiles archive (needs tippecanoe).")] = True,
) -> None:
    """Write the public data version (marts, fact sheets, tiles, manifest) to data/public/<version>/."""
    from engine.export.artifacts import write_version
    from engine.export.build import build_marts

    settings = Settings()
    try:
        marts = build_marts(muni, settings=settings)
        folder = write_version(marts, settings.public_dir, version, tiles=tiles)
    except (KeyError, FileNotFoundError, FileExistsError, ValueError) as error:
        raise _fail(error) from error
    typer.echo(f"{marts.scope} data version {version}: {folder}")
