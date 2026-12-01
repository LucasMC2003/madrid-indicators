"""Validated, atomic read/write of canonical tables as (Geo)Parquet.

Layout under ``silver_dir``:
``<table>/region/part-0.parquet`` or ``<table>/cmun=<INE5>/part-0.parquet`` (hive style).
"""

import logging
import os
import re
import tempfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pandera.errors
import pyarrow.parquet as pq

from engine.config import Settings
from engine.schemas import CMUN_PATTERN, TableSpec

logger = logging.getLogger(__name__)

PART_FILE = "part-0.parquet"


class ContractError(ValueError):
    """A table does not satisfy its contract and was not written."""


def table_path(spec: TableSpec, settings: Settings, cmun: str | None = None) -> Path:
    """Path of one partition of ``spec``."""
    if spec.partitioning == "region":
        if cmun is not None:
            raise ValueError(f"{spec.name} is a region table; do not pass cmun")
        return settings.silver_dir / spec.name / "region" / PART_FILE
    if cmun is None:
        raise ValueError(f"{spec.name} is partitioned by cmun; pass cmun")
    if not re.fullmatch(CMUN_PATTERN, cmun):
        raise ValueError(f"invalid cmun {cmun!r}: expected a 5-digit INE code of Madrid (28xxx)")
    return settings.silver_dir / spec.name / f"cmun={cmun}" / PART_FILE


def validate(df: pd.DataFrame, spec: TableSpec, cmun: str | None = None) -> pd.DataFrame:
    """Return ``df`` validated (and coerced) against the contract of ``spec``."""
    try:
        validated = spec.model.validate(df, lazy=True)
    except (pandera.errors.SchemaErrors, pandera.errors.SchemaError) as exc:
        raise ContractError(f"{spec.name}: contract violated\n{exc}") from exc
    if cmun is not None and "cmun" in validated.columns:
        foreign = sorted(set(validated["cmun"]) - {cmun})
        if foreign:
            raise ContractError(f"{spec.name}: partition cmun={cmun} contains rows of {foreign[:5]}")
    return validated


def write_table(
    df: pd.DataFrame, spec: TableSpec, *, cmun: str | None = None, settings: Settings | None = None
) -> Path:
    """Validate ``df`` and atomically replace the partition file. Returns its path."""
    settings = settings or Settings()
    path = table_path(spec, settings, cmun)
    validated = validate(df, spec, cmun)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".parquet")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        _write_parquet(validated, tmp, spec)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    logger.info("Wrote %s (%d rows) to %s", spec.name, len(validated), path)
    return path


def _write_parquet(df: pd.DataFrame, path: Path, spec: TableSpec) -> None:
    if isinstance(df, gpd.GeoDataFrame):
        df.to_parquet(path, index=False)
    else:
        df.to_parquet(path, index=False, engine="pyarrow")
    table = pq.read_table(path)
    metadata = dict(table.schema.metadata or {})
    metadata[b"engine.table"] = spec.name.encode()
    metadata[b"engine.schema_version"] = str(spec.version).encode()
    pq.write_table(table.replace_schema_metadata(metadata), path)


def read_table(spec: TableSpec, *, cmun: str | None = None, settings: Settings | None = None) -> pd.DataFrame:
    """Read a region table, one municipal partition, or all municipal partitions."""
    settings = settings or Settings()
    if spec.partitioning == "region" or cmun is not None:
        paths = [table_path(spec, settings, cmun)]
    else:
        paths = sorted((settings.silver_dir / spec.name).glob(f"cmun=*/{PART_FILE}"))
    missing = [p for p in paths if not p.is_file()]
    if missing or not paths:
        raise FileNotFoundError(f"{spec.name}: no data at {missing or settings.silver_dir / spec.name}")

    reader = gpd.read_parquet if spec.is_spatial else pd.read_parquet
    frames = [reader(p) for p in paths]
    if len(frames) == 1:
        return frames[0]
    combined = pd.concat(frames, ignore_index=True)
    return gpd.GeoDataFrame(combined, crs=frames[0].crs) if spec.is_spatial else combined
