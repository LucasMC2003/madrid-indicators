"""Public marts: sections, ZBS, municipalities, facilities and class breaks (docs/DATA_PRODUCT.md)."""

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point, box

from engine.export.marts import (
    PER_THOUSAND,
    class_breaks,
    facilities_mart,
    municipalities_mart,
    sections_mart,
    zbs_mart,
)

CRS = "EPSG:25830"


@pytest.fixture
def geography():
    municipalities = gpd.GeoDataFrame(
        {"cmun": ["28001", "28002"], "name": ["Uno", "Dos"]},
        geometry=[box(0, 0, 2000, 1000), box(2000, 0, 4000, 1000)],
        crs=CRS,
    )
    sections = gpd.GeoDataFrame(
        {
            "section_id": ["2800101001", "2800101002", "2800201001", "2800201002"],
            "cmun": ["28001", "28001", "28002", "28002"],
        },
        geometry=[
            box(0, 0, 1000, 1000),
            box(1000, 0, 2000, 1000),
            box(2000, 0, 3000, 1000),
            box(3000, 0, 4000, 1000),
        ],
        crs=CRS,
    )
    zbs = gpd.GeoDataFrame(
        {"codigo_geo": ["001", "002"], "zona_basic": ["Norte", "Sur"], "pob_pad19": [100, 200]},
        geometry=[box(0, 0, 1500, 1000), box(1500, 0, 4000, 1000)],
        crs=CRS,
    )
    nodes = pd.DataFrame(
        {
            "node_id": ["a", "b", "c", "d"],
            "section_id": ["2800101001", "2800101001", "2800101002", "2800201001"],
            "cmun": ["28001", "28001", "28001", "28002"],
            "population": [30, 10, 12, 50],
            "x": [100.0, 900.0, 1600.0, 2500.0],
            "y": [500.0, 500.0, 500.0, 500.0],
            "e2sfca": [0.002, 0.006, 0.001, 0.004],
            "two_sfca": [0.003, 0.003, 0.002, 0.005],
            "outside_share": [0.0, 0.5, 1.0, 0.25],
            "nearest_id": ["h1", "h1", "h1", "h2"],
            "nearest_m": [1.0, 2.0, 3.0, 4.0],
        }
    )
    census = pd.DataFrame(
        {"section_id": ["2800101001", "2800101002", "2800201001"], "population": [39, 12, 51]}
    )
    hospitals = gpd.GeoDataFrame(
        {
            "facility_id": ["h1", "h2", "h3"],
            "kind": ["hospital"] * 3,
            "cmun": ["28001", "28002", "28002"],
            "name": ["H Uno", "H Dos", "Sin camas"],
            "capacity": [100.0, 50.0, None],
            "ownership": ["public", "private", None],
            "subtype": ["Hospitales Generales", "Otros", None],
            "n_services": pd.array([10, 5, None], dtype="Int64"),
        },
        geometry=[Point(1000, 500), Point(3500, 500), Point(3900, 900)],
        crs=CRS,
    )
    return municipalities, sections, zbs, nodes, census, hospitals


def test_sections_are_population_weighted_means_per_thousand(geography):
    municipalities, sections, zbs, nodes, census, hospitals = geography
    mart = sections_mart(sections, municipalities, census, nodes, zbs, hospitals).set_index("section_id")

    first = mart.loc["2800101001"]
    assert first["e2sfca"] == pytest.approx((30 * 0.002 + 10 * 0.006) / 40 * PER_THOUSAND)
    assert first["population"] == 39
    assert first["municipality"] == "Uno"
    assert first["zbs_code"] == "001"
    # share of E2SFCA from outside: sum(w e s) / sum(w e)
    assert first["share_supply_outside_municipality"] == pytest.approx(
        (10 * 0.006 * 0.5) / (30 * 0.002 + 10 * 0.006)
    )
    assert first["nearest_hospital_id"] == "h1"
    assert first["nearest_hospital_m"] == 700  # weighted centroid (300, 500) to h1 (1000, 500)
    assert mart.loc["2800201002", "population"] is pd.NA or pd.isna(mart.loc["2800201002", "population"])
    assert pd.isna(mart.loc["2800201002", "e2sfca"])


def test_section_ranks_region_and_municipality(geography):
    municipalities, sections, zbs, nodes, census, hospitals = geography
    mart = sections_mart(sections, municipalities, census, nodes, zbs, hospitals).set_index("section_id")
    assert mart["rank_region"].tolist()[:3] == [2, 3, 1]
    assert mart.loc["2800101001", "rank_municipality"] == 1
    assert mart.loc["2800101002", "rank_municipality"] == 2
    assert pd.isna(mart.loc["2800201002", "rank_region"])


def test_sections_carry_per_model_scores(geography):
    municipalities, sections, zbs, nodes, census, hospitals = geography
    models = pd.DataFrame({"section_id": ["2800101001"], "model": ["kmeans"], "e2sfca": [0.005]})
    mart = sections_mart(sections, municipalities, census, nodes, zbs, hospitals, models).set_index(
        "section_id"
    )
    assert mart.loc["2800101001", "e2sfca_kmeans"] == pytest.approx(5.0)
    assert pd.isna(mart.loc["2800101002", "e2sfca_kmeans"])


def test_zbs_population_is_modelled_and_rounded_to_five(geography):
    _, _, zbs, nodes, _, _ = geography
    mart = zbs_mart(zbs, nodes).set_index("zbs_code")
    assert mart.loc["001", "population_est"] == 40  # nodes a + b = 40
    assert mart.loc["002", "population_est"] == 60  # 62 -> 60
    assert mart.loc["002", "cmuns"] == ["28001", "28002"]
    assert mart.loc["001", "population_padron_2019"] == 100
    assert mart.loc["001", "rank_region"] in (1, 2)


def test_municipalities_neighbours_border_and_counts(geography):
    municipalities, sections, _, nodes, census, hospitals = geography
    population = pd.DataFrame(
        {
            "cmun": ["28001", "28002", "28001"],
            "year": [2021, 2021, 2024],
            "source": ["censo", "censo", "padron"],
            "population": [52, 51, 60],
        }
    )
    mart = municipalities_mart(
        municipalities, population, nodes, sections, hospitals, {"28001": ["kmeans"]}, border_m=3600
    ).set_index("cmun")
    assert mart.loc["28001", "neighbours"] == ["28002"]
    assert mart.loc["28001", "population_censo_2021"] == 52
    assert mart.loc["28001", "population_padron_2024"] == 60
    assert pd.isna(mart.loc["28002", "population_padron_2024"])
    assert mart.loc["28001", "n_sections"] == 2
    assert mart.loc["28002", "n_hospitals"] == 1  # only hospitals with beds
    assert bool(mart.loc["28001", "community_border"])
    assert mart.loc["28001", "models_available"] == ["kmeans"]
    assert mart.loc["28002", "models_available"] == []
    assert mart.loc["28001", "e2sfca"] == round((30 * 2 + 10 * 6 + 12 * 1) / 52, 3)  # 3 decimals


def test_facilities_mart_lists_hospitals_with_wgs84_coordinates(geography):
    *_, hospitals = geography
    mart = facilities_mart(hospitals)
    assert mart["facility_id"].tolist() == ["h1", "h2", "h3"]
    assert pd.isna(mart.loc[2, "beds"])
    assert mart.crs.to_epsg() == 4326


def test_class_breaks_are_fisher_jenks_upper_bounds_rounded():
    values = pd.Series([1, 2, 3, 10, 11, 12, 30, 31, 50, 51, 52.0, np.nan])
    breaks = class_breaks(values, k=5)
    assert breaks == {"min": 1.0, "upper": [1.0, 3.0, 12.0, 31.0, 52.0]}
