"""Write one immutable public data version: tables, fact sheets, search index, schemas, PMTiles, manifest.

Layout and contents: docs/DATA_PRODUCT.md. The folder is written to a temporary sibling and renamed at the
end, so a version either exists complete or not at all; an existing version is never overwritten.
"""

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd
from pydantic import BaseModel
from shapely.geometry import box

from engine import __version__
from engine.export import metadata
from engine.export.contracts import SCHEMAS, VERSION_PATTERN, ClassBreaks, FileEntry, Manifest
from engine.export.disclosure import CELL_SIZE_M
from engine.export.marts import class_breaks
from engine.export.sheets import fact_sheets, model_columns, search_index

logger = logging.getLogger(__name__)

WGS84 = "EPSG:4326"
CLASSES = 5
MIN_CLASSES = 2
COORD_DECIMALS = 6
SECTION_COLUMNS = [
    "section_id",
    "cmun",
    "municipality",
    "zbs_code",
    "population",
    "e2sfca",
    "two_sfca",
    "rank_region",
    "rank_municipality",
    "share_supply_outside_municipality",
    "nearest_hospital_id",
    "nearest_hospital_m",
]
ZBS_COLUMNS = [
    "zbs_code",
    "name",
    "cmuns",
    "population_est",
    "population_padron_2019",
    "e2sfca",
    "two_sfca",
    "rank_region",
    "share_supply_outside_municipality",
]
MUNICIPALITY_COLUMNS = [
    "cmun",
    "name",
    "population_censo_2021",
    "population_padron_2024",
    "e2sfca",
    "two_sfca",
    "rank_region",
    "share_supply_outside_municipality",
    "n_sections",
    "n_hospitals",
    "neighbours",
    "community_border",
    "models_available",
]
GRID_COLUMNS = ["cell_id", "cmun", "population_est", "band"]
FACILITY_COLUMNS = [
    "facility_id",
    "name",
    "cmun",
    "municipality",
    "beds",
    "ownership",
    "hospital_class",
    "n_services",
]
LAYERS: dict[str, dict] = {
    "municipalities": {
        "minzoom": 5,
        "maxzoom": 12,
        "properties": ["cmun", "name", "e2sfca", "two_sfca", "rank_region"],
    },
    "zbs": {
        "minzoom": 6,
        "maxzoom": 13,
        "properties": ["zbs_code", "name", "population_est", "e2sfca", "two_sfca"],
    },
    "sections": {
        "minzoom": 7,
        "maxzoom": 14,
        "properties": [
            "section_id",
            "cmun",
            "municipality",
            "population",
            "e2sfca",
            "two_sfca",
            "rank_region",
            "rank_municipality",
            "share_supply_outside_municipality",
            "zbs_code",
        ],
    },
    "grid_250m": {"minzoom": 9, "maxzoom": 14, "properties": ["cell_id", "cmun", "population_est", "band"]},
    "facilities": {"minzoom": 5, "maxzoom": 14, "properties": FACILITY_COLUMNS},
}


@dataclass(frozen=True)
class Marts:
    """The five public marts plus provenance (``scope`` is ``partial`` for fixtures and subsets)."""

    sections: gpd.GeoDataFrame
    zbs: gpd.GeoDataFrame
    municipalities: gpd.GeoDataFrame
    grid: pd.DataFrame
    facilities: gpd.GeoDataFrame
    scope: str
    runs: dict[str, str] = field(default_factory=dict)


def write_version(
    marts: Marts, root: Path, version: str, *, created: str | None = None, tiles: bool = True
) -> Path:
    """Write ``root/<version>/`` and return it. Raises ``FileExistsError`` if the version exists."""
    if not re.fullmatch(VERSION_PATTERN, version):
        raise ValueError(f"invalid version {version!r}: expected lowercase letters, digits and '-'")
    target = root / version
    if target.exists():
        raise FileExistsError(f"data version {version} already exists at {target}; versions are immutable")
    root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{version}.", dir=root))
    try:
        _write_contents(marts, staging, version, created or datetime.now(UTC).isoformat(), tiles)
        staging.rename(target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    logger.info("data version %s written to %s", version, target)
    return target


def _write_contents(marts: Marts, folder: Path, version: str, created: str, tiles: bool) -> None:
    _write_tables(marts, folder / "tables")
    for cmun, sheet in fact_sheets(
        version, marts.municipalities, marts.sections, marts.zbs, marts.facilities
    ).items():
        _write_json(folder / "sheets" / "municipalities" / f"{cmun}.json", sheet)
    _write_json(
        folder / "index" / "search.json",
        search_index(version, marts.municipalities, marts.sections, marts.zbs, marts.facilities),
    )
    for name, model in SCHEMAS.items():
        _write_text(folder / "schemas" / f"{name}.schema.json", _dumps(model.model_json_schema()))
    if tiles:
        _write_tiles(marts, folder / "tiles" / "indicators.pmtiles")
    manifest = Manifest(
        version=version,
        created=created,
        engine_version=__version__,
        scope=marts.scope,
        municipalities=sorted(marts.municipalities["cmun"]),
        data_dates=metadata.DATA_DATES,
        parameters=metadata.PARAMETERS,
        disclosure=metadata.DISCLOSURE,
        runs=dict(sorted(marts.runs.items())),
        attributions=metadata.ATTRIBUTIONS,
        method_note=metadata.METHOD_NOTE,
        class_breaks=_class_breaks(marts.sections),
        layers={name: spec["properties"] for name, spec in LAYERS.items()} if tiles else {},
        files=_file_entries(folder),
    )
    _write_json(folder / "manifest.json", manifest)


def _class_breaks(sections: pd.DataFrame) -> dict[str, ClassBreaks]:
    """Fisher-Jenks breaks with up to 5 classes (fewer when a partial export has fewer distinct values)."""
    breaks = {}
    for column in ("e2sfca", "two_sfca"):
        distinct = sections[column].dropna().nunique()
        if distinct >= MIN_CLASSES:
            breaks[column] = ClassBreaks(**class_breaks(sections[column], k=min(CLASSES, distinct)))
        else:
            logger.warning("%s has %d distinct values: no class breaks", column, distinct)
    return breaks


# --- serialization -------------------------------------------------------------------------------


def _dumps(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_json(path: Path, model: BaseModel) -> None:
    _write_text(path, _dumps(model.model_dump(mode="json")))


def _joined(value: object) -> object:
    return ";".join(value) if isinstance(value, list) else value


def _csv(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.map(_joined).to_csv(path, index=False, lineterminator="\n", encoding="utf-8")


def _write_tables(marts: Marts, folder: Path) -> None:
    sections = marts.sections[SECTION_COLUMNS + model_columns(marts.sections)]
    _csv(sections, folder / "sections.csv")
    _csv(marts.zbs[ZBS_COLUMNS], folder / "zbs.csv")
    _csv(marts.municipalities[MUNICIPALITY_COLUMNS], folder / "municipalities.csv")
    _csv(published_grid(marts.grid)[GRID_COLUMNS], folder / "grid_250m.csv")
    facilities = marts.facilities.to_crs(WGS84)
    table = facilities[FACILITY_COLUMNS].assign(
        lon=facilities.geometry.x.round(COORD_DECIMALS), lat=facilities.geometry.y.round(COORD_DECIMALS)
    )
    _csv(table, folder / "facilities.csv")


def published_grid(grid: pd.DataFrame) -> pd.DataFrame:
    """Cells that may be published: suppressed cells are dropped, exact counts never leave."""
    return grid.loc[~grid["suppressed"], GRID_COLUMNS].sort_values("cell_id").reset_index(drop=True)


def grid_geometry(cells: pd.DataFrame, crs: str) -> gpd.GeoDataFrame:
    corners = cells["cell_id"].str.extract(r"^E(\d+)N(\d+)$").astype(int)
    squares = [box(x, y, x + CELL_SIZE_M, y + CELL_SIZE_M) for x, y in corners.itertuples(index=False)]
    return gpd.GeoDataFrame(cells, geometry=squares, crs=crs)


def _file_entries(folder: Path) -> list[FileEntry]:
    entries = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        data = path.read_bytes()
        entries.append(
            FileEntry(
                path=path.relative_to(folder).as_posix(),
                sha256=hashlib.sha256(data).hexdigest(),
                bytes=len(data),
            )
        )
    return entries


# --- vector tiles ----------------------------------------------------------------------------------


def _layer_frames(marts: Marts) -> dict[str, gpd.GeoDataFrame]:
    return {
        "municipalities": marts.municipalities,
        "zbs": marts.zbs,
        "sections": marts.sections,
        "grid_250m": grid_geometry(published_grid(marts.grid), marts.sections.crs),
        "facilities": marts.facilities,
    }


def _write_tiles(marts: Marts, target: Path) -> None:
    """One PMTiles archive with every layer (tippecanoe, pinned in CI; see ADR-0010)."""
    executable = shutil.which("tippecanoe")
    if executable is None:
        raise FileNotFoundError(
            "tippecanoe is not installed (brew install tippecanoe, or the CI Docker image)"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        command = [
            executable,
            "-o",
            str(target),
            "--force",
            "--quiet",
            "--detect-shared-borders",
            "--no-tile-size-limit",
            "-Z",
            "5",
            "-z",
            "14",
        ]
        for name, frame in _layer_frames(marts).items():
            spec = LAYERS[name]
            path = Path(tmp) / f"{name}.geojson"
            frame[[*spec["properties"], "geometry"]].to_crs(WGS84).to_file(path, driver="GeoJSON")
            layer = {"file": str(path), "layer": name, "minzoom": spec["minzoom"], "maxzoom": spec["maxzoom"]}
            command += ["-L", json.dumps(layer)]
        env = {**os.environ, "TIPPECANOE_MAX_THREADS": "1"}  # deterministic tile order
        subprocess.run(command, check=True, env=env, capture_output=True, text=True)
