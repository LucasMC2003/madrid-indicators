"""Command-line interface: ``engine --help``."""

import json
import logging
from typing import Annotated

import pyarrow.parquet as pq
import typer

from engine import __version__
from engine.config import DataDirError, Settings
from engine.manifest import Manifest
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
