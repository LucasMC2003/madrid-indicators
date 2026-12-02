"""Public marts: sections, ZBS, municipalities, facilities and class breaks (docs/DATA_PRODUCT.md)."""

import numpy as np
import pandas as pd
import pytest

from engine.export.marts import (
    PER_THOUSAND,
    class_breaks,
    facilities_mart,
    municipalities_mart,
    sections_mart,
    zbs_mart,
)

CRS = "EPSG:25830"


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


def test_facilities_mart_names_their_municipality(geography):
    *_, hospitals = geography
    names = pd.Series({"28001": "Uno", "28002": "Dos"})
    mart = facilities_mart(hospitals, names)
    assert mart["municipality"].tolist() == ["Uno", "Dos", "Dos"]
