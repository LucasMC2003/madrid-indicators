"""Census hold-out validation of dasymetric proxies (stage 2 S1b, ADR-0006, label 'addition').

Two sections: S1 (observed 60) and S2 (observed 40), total 100. Parcels: A in S1 (3 dwellings,
100 m², V), B in S2 (1 dwelling, 300 m², V). Proxy shares → predictions:
  dwellings 3:1 → 75 / 25 → WAPE = (15 + 15) / 100 = 0.30
  parcel area 100:300 → 25 / 75 → WAPE = (35 + 35) / 100 = 0.70
"""

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from engine.evaluation.holdout import section_holdout
from engine.models.dasymetric import DasymetricInputs, LanduseParams

S1, S2 = "2803501001", "2803501002"


def inputs(population: dict[str, int]) -> DasymetricInputs:
    sections = gpd.GeoDataFrame(
        {"section_id": list(population), "cmun": "28035", "district_id": "2803501"},
        geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10)][: len(population)],
        crs="EPSG:25830",
    )
    parcels = gpd.GeoDataFrame(
        {"refcat": ["A" * 14, "B" * 14], "cmun": "28035", "area_m2": [100.0, 300.0]},
        geometry=[box(1, 1, 2, 2), box(11, 1, 12, 2)],
        crs="EPSG:25830",
    )
    attributes = pd.DataFrame(
        {
            "refcat": ["A" * 14, "B" * 14],
            "cmun": "28035",
            "dwellings": [3, 1],
            "residential_area_m2": [200.0, 200.0],
            "dominant_use": ["V", "V"],
        }
    )
    shares = pd.DataFrame(
        {"refcat": ["A" * 14, "B" * 14], "cmun": "28035", "section_id": [S1, S2], "overlap_share": [1.0, 1.0]}
    )
    return DasymetricInputs(
        cmun="28035",
        parcels=parcels,
        attributes=attributes,
        parcel_sections=shares,
        section_population=pd.DataFrame(
            {"section_id": list(population), "population": list(population.values())}
        ),
        sections=sections,
        cadastral_points=pd.DataFrame({"refcat": [], "x": [], "y": []}),
    )


def metric(results: pd.DataFrame, proxy: str, name: str) -> float:
    return results.query("proxy == @proxy and metric == @name")["value"].item()


def test_wape_of_each_proxy_is_hand_computed() -> None:
    results = section_holdout(inputs({S1: 60, S2: 40}), LanduseParams())

    assert metric(results, "dwellings", "wape") == pytest.approx(0.30)
    assert metric(results, "parcel_area", "wape") == pytest.approx(0.70)
    assert metric(results, "built_area", "wape") == pytest.approx(0.20)  # 50 / 50 → (10 + 10) / 100


def test_landuse_proxy_uses_the_thesis_weights() -> None:
    results = section_holdout(inputs({S1: 60, S2: 40}), LanduseParams())

    # both V → same weight → shares 100:300 like parcel area
    assert metric(results, "landuse", "wape") == pytest.approx(0.70)


def test_mean_absolute_error_and_section_count_are_reported() -> None:
    results = section_holdout(inputs({S1: 60, S2: 40}), LanduseParams())

    assert metric(results, "dwellings", "mae") == pytest.approx(15.0)
    assert metric(results, "dwellings", "sections") == 2
    assert set(results["label"]) == {"addition"}


def test_single_section_municipalities_are_skipped() -> None:
    assert section_holdout(inputs({S1: 60}), LanduseParams()).empty


def test_dwellings_per_resident_is_reported_for_stratification() -> None:
    results = section_holdout(inputs({S1: 60, S2: 40}), LanduseParams())

    assert metric(results, "dwellings", "dwellings_per_resident") == pytest.approx(4 / 100)
