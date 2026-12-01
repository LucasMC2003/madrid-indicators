"""Command-line interface: ``engine --help``."""

import logging

import typer

from engine import __version__
from engine.config import Settings

app = typer.Typer(help="Geospatial indicator engine for the Community of Madrid.", no_args_is_help=True)


@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", "-v", help="Debug logging.")) -> None:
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
