"""Canonical table contracts (ADR-0002).

Each table is described by a :class:`TableSpec`: a pandera model, its partitioning and a schema
version. Concrete contracts are added next to the adapter that produces them (plan S3-S4) and
registered in :data:`REGISTRY`.
"""

from dataclasses import dataclass
from typing import Literal

import pandas as pd
import pandera.pandas as pa
from pandera.typing import Series
from pandera.typing.geopandas import GeoSeries

from engine.config import TARGET_EPSG

CMUN_PATTERN = r"^28\d{3}$"
REFCAT_PATTERN = r"^[0-9A-Z]{14}$"
SECTION_PATTERN = r"^28\d{8}$"

RUN_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"

Partitioning = Literal["region", "cmun", "run", "run_cmun"]
PARTITION_KEYS: dict[str, tuple[str, ...]] = {
    "region": (),
    "cmun": ("cmun",),
    "run": ("run_id",),
    "run_cmun": ("run_id", "cmun"),
}


class GeoModel(pa.DataFrameModel):
    """Base contract for spatial tables: non-null geometry in EPSG:25830."""

    geometry: GeoSeries = pa.Field(nullable=False)

    @pa.dataframe_check(error=f"CRS must be EPSG:{TARGET_EPSG}")
    @classmethod
    def crs_is_target(cls, df: pd.DataFrame) -> bool:
        crs = getattr(df, "crs", None)
        return crs is not None and crs.to_epsg() == TARGET_EPSG

    @pa.dataframe_check(error="geometries must be valid and non-empty")
    @classmethod
    def geometries_are_valid(cls, df: pd.DataFrame) -> bool:
        geometry = df.geometry
        return bool(geometry.is_valid.all() and not geometry.is_empty.any())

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


# --- Cadastre: CAT alphanumeric data (plan S3) --------------------------------------------


class CadastralParcels(pa.DataFrameModel):
    """One row per parcel and CAT file (record 11)."""

    refcat: Series[str] = pa.Field(str_matches=REFCAT_PATTERN)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    source: Series[str] = pa.Field(isin=["U", "R"])
    land_area_m2: Series[float] = pa.Field(ge=0)
    built_area_m2: Series[float] = pa.Field(ge=0)
    x: Series[float] = pa.Field(nullable=True)
    y: Series[float] = pa.Field(nullable=True)

    @pa.dataframe_check(error="(refcat, source) must be unique")
    @classmethod
    def unique_key(cls, df: pd.DataFrame) -> bool:
        return not df.duplicated(["refcat", "source"]).any()

    class Config:
        strict = "filter"
        coerce = True


class CadastralUnits(pa.DataFrameModel):
    """One row per property (bien inmueble, record 15)."""

    refcat: Series[str] = pa.Field(str_matches=REFCAT_PATTERN)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    source: Series[str] = pa.Field(isin=["U", "R"])
    unit_seq: Series[int] = pa.Field(ge=0)
    unit_class: Series[str] = pa.Field(isin=["UR", "RU", "BI"])
    use_code: Series[str] = pa.Field(nullable=True, str_length={"min_value": 1, "max_value": 1})
    built_area_m2: Series[float] = pa.Field(ge=0)
    year_built: Series[pd.Int64Dtype] = pa.Field(nullable=True, ge=1000, le=2100)

    @pa.dataframe_check(error="(refcat, source, unit_seq) must be unique")
    @classmethod
    def unique_key(cls, df: pd.DataFrame) -> bool:
        return not df.duplicated(["refcat", "source", "unit_seq"]).any()

    class Config:
        strict = "filter"
        coerce = True


class ParcelAttributes(pa.DataFrameModel):
    """Per-parcel attributes derived from the properties (record 15)."""

    refcat: Series[str] = pa.Field(str_matches=REFCAT_PATTERN, unique=True)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    dwellings: Series[int] = pa.Field(ge=0)
    residential_area_m2: Series[float] = pa.Field(ge=0)
    dominant_use: Series[str] = pa.Field(nullable=True)

    class Config:
        strict = "filter"
        coerce = True


register(TableSpec("cadastral_parcels", CadastralParcels, "cmun"))
register(TableSpec("cadastral_units", CadastralUnits, "cmun"))
register(TableSpec("parcel_attributes", ParcelAttributes, "cmun"))


# --- Administrative boundaries (plan S4a) ----------------------------------------------------

DISTRICT_PATTERN = r"^28\d{5}$"


class Municipalities(GeoModel):
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN, unique=True)
    name: Series[str] = pa.Field(str_length={"min_value": 1})


class CensusSections(GeoModel):
    section_id: Series[str] = pa.Field(str_matches=SECTION_PATTERN, unique=True)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    district_id: Series[str] = pa.Field(str_matches=DISTRICT_PATTERN)


register(TableSpec("municipalities", Municipalities, "region"))
register(TableSpec("census_sections", CensusSections, "region"))


# --- Population (plan S4b) -------------------------------------------------------------------


class SectionPopulation(pa.DataFrameModel):
    section_id: Series[str] = pa.Field(str_matches=SECTION_PATTERN, unique=True)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    population: Series[int] = pa.Field(ge=0)
    year: Series[int] = pa.Field(ge=1900, le=2100)

    @pa.dataframe_check(error="section_id must start with its cmun")
    @classmethod
    def section_in_municipality(cls, df: pd.DataFrame) -> bool:
        return bool((df["section_id"].str[:5] == df["cmun"]).all())

    class Config:
        strict = "filter"
        coerce = True


class MunicipalPopulation(pa.DataFrameModel):
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    year: Series[int] = pa.Field(ge=1900, le=2100)
    source: Series[str] = pa.Field(isin=["censo", "padron"])
    population: Series[int] = pa.Field(ge=0)
    section_total: Series[pd.Int64Dtype] = pa.Field(nullable=True, ge=0)
    # population - section_total; INE confidentiality perturbation, multiple of 3, may be negative
    section_gap: Series[pd.Int64Dtype] = pa.Field(nullable=True)

    @pa.dataframe_check(error="(cmun, year, source) must be unique")
    @classmethod
    def unique_key(cls, df: pd.DataFrame) -> bool:
        return not df.duplicated(["cmun", "year", "source"]).any()

    class Config:
        strict = "filter"
        coerce = True


register(TableSpec("section_population", SectionPopulation, "region"))
register(TableSpec("municipal_population", MunicipalPopulation, "region"))


# --- Cadastral cartography (plan S4d) ------------------------------------------------------


class Parcels(GeoModel):
    refcat: Series[str] = pa.Field(str_matches=REFCAT_PATTERN, unique=True)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    parcel_type: Series[str] = pa.Field(str_length={"min_value": 1})
    area_m2: Series[float] = pa.Field(ge=0)


class ParcelSections(pa.DataFrameModel):
    refcat: Series[str] = pa.Field(str_matches=REFCAT_PATTERN)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    section_id: Series[str] = pa.Field(str_matches=SECTION_PATTERN)
    overlap_share: Series[float] = pa.Field(gt=0, le=1 + 1e-9)

    @pa.dataframe_check(error="overlap shares must sum to 1 per parcel")
    @classmethod
    def shares_sum_to_one(cls, df: pd.DataFrame) -> bool:
        return bool(((df.groupby("refcat")["overlap_share"].sum() - 1).abs() < 1e-6).all())

    @pa.dataframe_check(error="(refcat, section_id) must be unique")
    @classmethod
    def unique_key(cls, df: pd.DataFrame) -> bool:
        return not df.duplicated(["refcat", "section_id"]).any()

    class Config:
        strict = "filter"
        coerce = True


register(TableSpec("parcels", Parcels, "cmun"))
register(TableSpec("parcel_sections", ParcelSections, "cmun"))


# --- Facilities (plan S4e) ----------------------------------------------------------------

FACILITY_KINDS = ["hospital", "health_centre", "pharmacy", "school"]


class Facilities(GeoModel):
    facility_id: Series[str] = pa.Field(unique=True, str_matches=r"^[a-z_]+:\S+$")
    kind: Series[str] = pa.Field(isin=FACILITY_KINDS)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    name: Series[str] = pa.Field(str_length={"min_value": 1})
    capacity: Series[float] = pa.Field(nullable=True, ge=0)
    ownership: Series[str] = pa.Field(nullable=True)
    subtype: Series[str] = pa.Field(nullable=True)
    n_services: Series[pd.Int64Dtype] = pa.Field(nullable=True, ge=0)
    cnh_ccn: Series[str] = pa.Field(nullable=True, str_matches=r"^\d{10}$")

    @pa.dataframe_check(error="facilities must be points")
    @classmethod
    def points_only(cls, df: pd.DataFrame) -> bool:
        return bool((df.geometry.geom_type == "Point").all())


register(TableSpec("facilities", Facilities, "region", version=2))


# --- Stage 2: model runs and outputs (plan stage 2 S0, ADR-0007) --------------------------------

RUN_ID_FIELD = {"str_matches": r"^[0-9a-f]{12}$"}
EVALUATION_LABELS = ["thesis", "addition"]
ALLOCATION_METHODS = ["dwellings", "built_area", "parcel_area", "landuse", "no_geometry", "no_parcels"]


class ModelRuns(pa.DataFrameModel):
    """Append-only registry of model and indicator runs."""

    run_id: Series[str] = pa.Field(unique=True, **RUN_ID_FIELD)
    model: Series[str] = pa.Field(str_length={"min_value": 1})
    params_json: Series[str]
    seed: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    code_version: Series[str]
    inputs_manifest: Series[str]
    created: Series[str]

    class Config:
        strict = "filter"
        coerce = True


class PopulationNodes(GeoModel):
    """Thesis Node (§4.2): nucleus point, population and attributes of one model node."""

    run_id: Series[str] = pa.Field(**RUN_ID_FIELD)
    node_id: Series[str] = pa.Field(unique=True, str_length={"min_value": 1})
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    section_id: Series[str] = pa.Field(nullable=True, str_matches=SECTION_PATTERN)
    land_use: Series[str] = pa.Field(nullable=True)
    population: Series[int] = pa.Field(ge=0)
    area_m2: Series[float] = pa.Field(nullable=True, ge=0)

    @pa.dataframe_check(error="population nodes must be Point geometries")
    @classmethod
    def points_only(cls, df: pd.DataFrame) -> bool:
        return bool((df.geometry.geom_type == "Point").all())


class NodeRegions(GeoModel):
    """Delimiting polygon of aggregated model nodes (parcel-level models reference ``parcels``)."""

    run_id: Series[str] = pa.Field(**RUN_ID_FIELD)
    node_id: Series[str] = pa.Field(unique=True)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)

    @pa.dataframe_check(error="node regions must be polygonal")
    @classmethod
    def polygons_only(cls, df: pd.DataFrame) -> bool:
        return bool(df.geometry.geom_type.isin(["Polygon", "MultiPolygon"]).all())


class NodeMembership(pa.DataFrameModel):
    """Which aggregated node each fine (dasymetric) node belongs to."""

    run_id: Series[str] = pa.Field(**RUN_ID_FIELD)
    fine_run_id: Series[str] = pa.Field(**RUN_ID_FIELD)
    fine_node_id: Series[str] = pa.Field(unique=True)
    node_id: Series[str]
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)

    class Config:
        strict = "filter"
        coerce = True


class AllocationReport(pa.DataFrameModel):
    """Census population per section: how much each dasymetric run allocated and how."""

    run_id: Series[str] = pa.Field(**RUN_ID_FIELD)
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    section_id: Series[str] = pa.Field(str_matches=SECTION_PATTERN)
    census_population: Series[int] = pa.Field(ge=0)
    allocated: Series[int] = pa.Field(ge=0)
    unallocated: Series[int] = pa.Field(ge=0)
    method: Series[str] = pa.Field(isin=ALLOCATION_METHODS)

    @pa.dataframe_check(
        error="per run and municipality, allocated + unallocated must equal census_population"
    )
    @classmethod
    def balanced(cls, df: pd.DataFrame) -> bool:
        totals = df.groupby(["run_id", "cmun"])[["allocated", "unallocated", "census_population"]].sum()
        return bool((totals["allocated"] + totals["unallocated"] == totals["census_population"]).all())

    @pa.dataframe_check(error="(run_id, section_id) must be unique")
    @classmethod
    def unique_key(cls, df: pd.DataFrame) -> bool:
        return not df.duplicated(["run_id", "section_id"]).any()

    class Config:
        strict = "filter"
        coerce = True


class Accessibility(pa.DataFrameModel):
    """Accessibility score per node; parameters live in ``model_runs``."""

    run_id: Series[str] = pa.Field(**RUN_ID_FIELD)
    node_id: Series[str]
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    indicator: Series[str] = pa.Field(isin=["2sfca", "e2sfca"])
    score: Series[float] = pa.Field(ge=0)

    @pa.dataframe_check(error="(run_id, node_id, indicator) must be unique")
    @classmethod
    def unique_key(cls, df: pd.DataFrame) -> bool:
        return not df.duplicated(["run_id", "node_id", "indicator"]).any()

    class Config:
        strict = "filter"
        coerce = True


class EvaluationResults(pa.DataFrameModel):
    """Metrics of one evaluation run (thesis benchmarks or labelled additions)."""

    run_id: Series[str] = pa.Field(**RUN_ID_FIELD)
    evaluation: Series[str]
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    model_run_id: Series[str] = pa.Field(**RUN_ID_FIELD)
    metric: Series[str]
    value: Series[float] = pa.Field(nullable=True)
    label: Series[str] = pa.Field(isin=EVALUATION_LABELS)

    class Config:
        strict = "filter"
        coerce = True


register(TableSpec("model_runs", ModelRuns, "region"))
register(TableSpec("population_nodes", PopulationNodes, "run_cmun"))
register(TableSpec("node_regions", NodeRegions, "run_cmun"))
register(TableSpec("node_membership", NodeMembership, "run_cmun"))
register(TableSpec("allocation_report", AllocationReport, "run_cmun"))
register(TableSpec("accessibility", Accessibility, "run_cmun"))
register(TableSpec("evaluation_results", EvaluationResults, "run"))
