"""Canonical table contracts (ADR-0002).

Each table is described by a :class:`TableSpec`: a pandera model, its partitioning and a schema
version. Concrete contracts are added next to the adapter that produces them (plan S3-S4) and
registered in :data:`REGISTRY`.
"""

from dataclasses import dataclass
from typing import Literal

import pandas as pd
import pandera.pandas as pa
from pandera.typing.geopandas import GeoSeries

from engine.config import TARGET_EPSG

CMUN_PATTERN = r"^28\d{3}$"
REFCAT_PATTERN = r"^[0-9A-Z]{14}$"
SECTION_PATTERN = r"^28\d{8}$"

Partitioning = Literal["region", "cmun"]


class GeoModel(pa.DataFrameModel):
    """Base contract for spatial tables: non-null geometry in EPSG:25830."""

    geometry: GeoSeries = pa.Field(nullable=False)

    @pa.dataframe_check(error=f"CRS must be EPSG:{TARGET_EPSG}")
    @classmethod
    def crs_is_target(cls, df: pd.DataFrame) -> bool:
        crs = getattr(df, "crs", None)
        return crs is not None and crs.to_epsg() == TARGET_EPSG

    class Config:
        strict = "filter"
        coerce = True


@dataclass(frozen=True)
class TableSpec:
    """Contract and storage layout of one canonical table."""

    name: str
    model: type[pa.DataFrameModel]
    partitioning: Partitioning
    version: int = 1

    @property
    def is_spatial(self) -> bool:
        return issubclass(self.model, GeoModel)


REGISTRY: dict[str, TableSpec] = {}


def register(spec: TableSpec) -> TableSpec:
    """Add a spec to the registry; names are unique."""
    if spec.name in REGISTRY:
        raise ValueError(f"Table {spec.name!r} is already registered")
    REGISTRY[spec.name] = spec
    return spec


def get_spec(name: str) -> TableSpec:
    try:
        return REGISTRY[name]
    except KeyError:
        raise KeyError(f"Unknown table {name!r}; known: {sorted(REGISTRY)}") from None
