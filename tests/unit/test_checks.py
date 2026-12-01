"""Cross-table checks reported in the manifest (plan S4c, S5a)."""

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from engine.checks import section_vintage


def sections(ids: list[str]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"section_id": ids, "cmun": [i[:5] for i in ids], "district_id": [i[:7] for i in ids]},
        geometry=[box(0, 0, 1, 1)] * len(ids),
        crs="EPSG:25830",
    )


def population(ids_and_counts: dict[str, int]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "section_id": list(ids_and_counts),
            "cmun": [i[:5] for i in ids_and_counts],
            "population": list(ids_and_counts.values()),
            "year": 2021,
        }
    )


def test_section_vintage_reports_census_sections_without_geometry() -> None:
    pop = population({"2807901001": 100, "2807901002": 300, "2803501001": 2166})
    geo = sections(["2807901001", "2803501001", "2807901099"])

    result = section_vintage(pop, geo)

    assert result.name == "section_vintage"
    assert result.metrics["sections_without_geometry"] == 1
    assert result.metrics["population_without_geometry"] == 300
    assert result.metrics["by_cmun"] == {"28079": 1}
    assert result.ok is False


def test_section_vintage_is_ok_when_all_sections_match() -> None:
    result = section_vintage(population({"2803501001": 2166}), sections(["2803501001"]))

    assert result.ok is True
    assert result.metrics["population_share_without_geometry"] == 0.0


def test_section_vintage_can_be_restricted_to_municipalities() -> None:
    pop = population({"2807901002": 300, "2803501001": 2166})

    result = section_vintage(pop, sections(["2803501001"]), cmuns=["28035"])

    assert result.ok is True
