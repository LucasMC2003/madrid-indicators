"""Contract registry and table IO (plan S2)."""

from pathlib import Path

import geopandas as gpd
import pandas as pd
import pandera.pandas as pa
import pyarrow.parquet as pq
import pytest
from pandera.typing import Series
from shapely.geometry import Point

from engine.config import Settings
from engine.io import ContractError, append_table, read_table, table_path, write_table
from engine.schemas import CMUN_PATTERN, GeoModel, TableSpec


class Towns(GeoModel):
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN, unique=True)
    population: Series[int] = pa.Field(ge=0)


class Counts(pa.DataFrameModel):
    cmun: Series[str] = pa.Field(str_matches=CMUN_PATTERN)
    value: Series[int] = pa.Field(ge=0)


REGION_SPEC = TableSpec(name="towns", model=Towns, partitioning="region", version=3)
CMUN_SPEC = TableSpec(name="counts", model=Counts, partitioning="cmun")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path)


def towns(**overrides: object) -> gpd.GeoDataFrame:
    data = {"cmun": ["28035", "28004"], "population": [2169, 9945]}
    data.update(overrides)
    return gpd.GeoDataFrame(data, geometry=[Point(480000, 4455000), Point(420000, 4460000)], crs="EPSG:25830")


def test_region_table_round_trips(settings: Settings) -> None:
    write_table(towns(), REGION_SPEC, settings=settings)

    result = read_table(REGION_SPEC, settings=settings)

    assert result.crs.to_epsg() == 25830
    assert list(result["cmun"]) == ["28035", "28004"]


def test_region_table_uses_region_partition_path(settings: Settings) -> None:
    path = write_table(towns(), REGION_SPEC, settings=settings)

    assert path == settings.silver_dir / "towns" / "region" / "part-0.parquet"


def test_municipal_table_uses_hive_partition_path(settings: Settings) -> None:
    df = pd.DataFrame({"cmun": ["28035"], "value": [1]})

    path = write_table(df, CMUN_SPEC, cmun="28035", settings=settings)

    assert path == settings.silver_dir / "counts" / "cmun=28035" / "part-0.parquet"


def test_reading_municipal_table_concatenates_partitions(settings: Settings) -> None:
    write_table(pd.DataFrame({"cmun": ["28035"], "value": [1]}), CMUN_SPEC, cmun="28035", settings=settings)
    write_table(pd.DataFrame({"cmun": ["28004"], "value": [2]}), CMUN_SPEC, cmun="28004", settings=settings)

    assert sorted(read_table(CMUN_SPEC, settings=settings)["value"]) == [1, 2]
    assert list(read_table(CMUN_SPEC, cmun="28004", settings=settings)["value"]) == [2]


def test_schema_version_is_stored_in_parquet_metadata(settings: Settings) -> None:
    path = write_table(towns(), REGION_SPEC, settings=settings)

    metadata = pq.read_metadata(path).metadata

    assert metadata[b"engine.table"] == b"towns"
    assert metadata[b"engine.schema_version"] == b"3"
    assert b"geo" in metadata


@pytest.mark.parametrize(
    "bad",
    [
        {"cmun": ["99999", "28004"]},
        {"population": [-1, 9945]},
        {"cmun": ["28035", "28035"]},
    ],
)
def test_contract_violations_are_rejected(settings: Settings, bad: dict) -> None:
    with pytest.raises(ContractError):
        write_table(towns(**bad), REGION_SPEC, settings=settings)


def test_wrong_crs_is_rejected(settings: Settings) -> None:
    with pytest.raises(ContractError, match="25830"):
        write_table(towns().set_crs("EPSG:4326", allow_override=True), REGION_SPEC, settings=settings)


def test_failed_write_leaves_previous_version_intact(settings: Settings) -> None:
    path = write_table(towns(), REGION_SPEC, settings=settings)

    with pytest.raises(ContractError):
        write_table(towns(population=[-1, -1]), REGION_SPEC, settings=settings)

    assert list(read_table(REGION_SPEC, settings=settings)["population"]) == [2169, 9945]
    assert [p.name for p in path.parent.iterdir()] == ["part-0.parquet"]


def test_municipal_table_requires_cmun_matching_its_rows(settings: Settings) -> None:
    df = pd.DataFrame({"cmun": ["28035"], "value": [1]})

    with pytest.raises(ValueError, match="cmun"):
        write_table(df, CMUN_SPEC, settings=settings)
    with pytest.raises(ContractError, match="28004"):
        write_table(df, CMUN_SPEC, cmun="28004", settings=settings)


def test_table_path_rejects_cmun_for_region_tables(settings: Settings) -> None:
    with pytest.raises(ValueError):
        table_path(REGION_SPEC, settings, cmun="28035")


@pytest.mark.parametrize("cmun", ["../x", "28", "2803X", "38035"])
def test_table_path_rejects_malformed_cmun(settings: Settings, cmun: str) -> None:
    with pytest.raises(ValueError, match="cmun"):
        table_path(CMUN_SPEC, settings, cmun=cmun)


# --- stage 2: run partitions and append-only tables (S0) --------------------------------------

RUN_SPEC = TableSpec(name="nodes", model=Counts, partitioning="run_cmun")
LOG_SPEC = TableSpec(name="log", model=Counts, partitioning="region")


def test_run_partitions_are_nested_hive_directories(settings: Settings) -> None:
    df = pd.DataFrame({"cmun": ["28035"], "value": [1]})

    path = write_table(df, RUN_SPEC, cmun="28035", run_id="abc123", settings=settings)

    assert path == settings.silver_dir / "nodes" / "run_id=abc123" / "cmun=28035" / "part-0.parquet"


def test_runs_do_not_overwrite_each_other(settings: Settings) -> None:
    write_table(
        pd.DataFrame({"cmun": ["28035"], "value": [1]}), RUN_SPEC, cmun="28035", run_id="a", settings=settings
    )
    write_table(
        pd.DataFrame({"cmun": ["28035"], "value": [2]}), RUN_SPEC, cmun="28035", run_id="b", settings=settings
    )

    assert read_table(RUN_SPEC, run_id="a", cmun="28035", settings=settings)["value"].tolist() == [1]
    assert read_table(RUN_SPEC, run_id="b", settings=settings)["value"].tolist() == [2]


def test_run_partitioned_table_requires_run_id(settings: Settings) -> None:
    with pytest.raises(ValueError, match="run_id"):
        table_path(RUN_SPEC, settings, cmun="28035")


@pytest.mark.parametrize("run_id", ["../x", "", "a/b"])
def test_run_id_is_validated(settings: Settings, run_id: str) -> None:
    with pytest.raises(ValueError, match="run_id"):
        table_path(RUN_SPEC, settings, cmun="28035", run_id=run_id)


def test_append_table_adds_rows_and_replaces_same_key(settings: Settings) -> None:
    append_table(pd.DataFrame({"cmun": ["28035"], "value": [1]}), LOG_SPEC, key=["cmun"], settings=settings)
    append_table(pd.DataFrame({"cmun": ["28004"], "value": [2]}), LOG_SPEC, key=["cmun"], settings=settings)
    append_table(pd.DataFrame({"cmun": ["28035"], "value": [3]}), LOG_SPEC, key=["cmun"], settings=settings)

    result = read_table(LOG_SPEC, settings=settings).sort_values("cmun")
    assert result["value"].tolist() == [2, 3]
