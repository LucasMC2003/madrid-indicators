"""Dasymetric models (stage 2 S1a, ADR-0005): thesis land-use method and dwellings addition.

Hand-computed case: two census sections S1 (100 people) and S2 (30 people).
Parcels: A (in S1, 4 dwellings, 200 m²), B (in S1, 1 dwelling, 400 m²), C (60 % S1 / 40 % S2,
5 dwellings, 100 m²), D (in S2, no dwellings, industrial, 1,000 m²). Diseminado E: 2 dwellings, no
polygon, CAT point inside S2.
"""

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, box

from engine.io import validate
from engine.models.dasymetric import (
    DasymetricInputs,
    DwellingsParams,
    LanduseParams,
    run_dwellings,
    run_landuse,
)
from engine.schemas import get_spec

S1, S2, S3 = "2803501001", "2803501002", "2803501003"
RUN = "0123456789ab"


def make_inputs(section_population: dict[str, int] | None = None) -> DasymetricInputs:
    sections = gpd.GeoDataFrame(
        {"section_id": [S1, S2], "cmun": "28035", "district_id": "2803501"},
        geometry=[box(0, 0, 100, 100), box(100, 0, 200, 100)],
        crs="EPSG:25830",
    )
    parcels = gpd.GeoDataFrame(
        {
            "refcat": ["A" * 14, "B" * 14, "C" * 14, "D" * 14],
            "cmun": "28035",
            "area_m2": [200.0, 400.0, 100.0, 1000.0],
        },
        geometry=[box(10, 10, 20, 30), box(30, 30, 50, 50), box(94, 0, 104, 10), box(150, 50, 190, 75)],
        crs="EPSG:25830",
    )
    attributes = pd.DataFrame(
        {
            "refcat": ["A" * 14, "B" * 14, "C" * 14, "D" * 14, "E" * 14],
            "cmun": "28035",
            "dwellings": [4, 1, 5, 0, 2],
            "residential_area_m2": [400.0, 90.0, 500.0, 0.0, 150.0],
            "dominant_use": ["V", "A", "V", "I", "V"],
        }
    )
    parcel_sections = pd.DataFrame(
        {
            "refcat": ["A" * 14, "B" * 14, "C" * 14, "C" * 14, "D" * 14],
            "cmun": "28035",
            "section_id": [S1, S1, S1, S2, S2],
            "overlap_share": [1.0, 1.0, 0.6, 0.4, 1.0],
        }
    )
    cadastral_points = pd.DataFrame({"refcat": ["E" * 14], "x": [120.0], "y": [80.0]})
    population = section_population or {S1: 100, S2: 30}
    section_population_frame = pd.DataFrame(
        {"section_id": list(population), "cmun": "28035", "population": list(population.values())}
    )
    return DasymetricInputs(
        cmun="28035",
        parcels=parcels,
        attributes=attributes,
        parcel_sections=parcel_sections,
        section_population=section_population_frame,
        sections=sections,
        cadastral_points=cadastral_points,
    )


# --- dwellings (addition) ---------------------------------------------------------------------


def test_dwellings_allocates_each_section_by_dwelling_share() -> None:
    nodes, _ = run_dwellings(make_inputs(), DwellingsParams())
    population = nodes.set_index("node_id")["population"]

    # S1 weights: A 4, B 1, C 5×0.6 = 3 → 100 × (4, 1, 3)/8 = 50, 12.5, 37.5
    #   → 50, 12/13, 37/38 (largest remainder)
    # S2 weights: C 5×0.4 = 2, E 2 → 30 × (2, 2)/4 = 15, 15
    assert population["A" * 14] == 50
    assert population["B" * 14] + population["C" * 14] == 50 + 15
    assert population["E" * 14] == 15
    assert "D" * 14 not in population.index  # no dwellings, no people
    assert nodes["population"].sum() == 130


def test_dwellings_nodes_are_exact_per_section() -> None:
    _, report = run_dwellings(make_inputs(), DwellingsParams())

    rows = report.set_index("section_id")
    assert rows.loc[S1, "allocated"] == 100
    assert rows.loc[S2, "allocated"] == 30
    assert set(rows["method"]) == {"dwellings"}


def test_diseminado_uses_its_cadastral_point() -> None:
    nodes, _ = run_dwellings(make_inputs(), DwellingsParams())

    diseminado = nodes.set_index("node_id").loc["E" * 14]
    assert diseminado.geometry.equals(Point(120, 80))
    assert pd.isna(diseminado["area_m2"])
    assert diseminado["section_id"] == S2


def test_split_parcel_takes_its_dominant_section() -> None:
    nodes, _ = run_dwellings(make_inputs(), DwellingsParams())

    assert nodes.set_index("node_id").loc["C" * 14, "section_id"] == S1


def test_section_without_dwellings_falls_back_to_built_then_parcel_area() -> None:
    inputs = make_inputs()
    no_dwellings = inputs.attributes.assign(dwellings=0)
    inputs = DasymetricInputs(**{**inputs.__dict__, "attributes": no_dwellings})

    nodes, report = run_dwellings(inputs, DwellingsParams())

    assert set(report["method"]) == {"built_area"}
    assert nodes["population"].sum() == 130


def test_section_without_geometry_is_reported_unallocated() -> None:
    nodes, report = run_dwellings(make_inputs({S1: 100, S2: 30, S3: 7}), DwellingsParams())

    row = report.set_index("section_id").loc[S3]
    assert (row["allocated"], row["unallocated"], row["method"]) == (0, 7, "no_geometry")
    assert nodes["population"].sum() == 130


# --- land use (thesis method) -----------------------------------------------------------------


def test_landuse_weights_parcel_area_by_land_use_and_matches_the_census_total() -> None:
    nodes, _ = run_landuse(make_inputs(), LanduseParams())
    population = nodes.set_index("node_id")["population"]

    # weights: A V 10×200 = 2000, B has a dwelling → V 10×400 = 4000, C V 10×100 = 1000, D I 0.1×1000 = 100
    # 130 × (2000, 4000, 1000, 100) / 7100 = 36.6, 73.2, 18.3, 1.8 → 37, 73, 18, 2 (largest remainder)
    assert population.to_dict() == {"A" * 14: 37, "B" * 14: 73, "C" * 14: 18, "D" * 14: 2}


def test_landuse_ignores_parcels_without_polygon() -> None:
    nodes, _ = run_landuse(make_inputs(), LanduseParams())

    assert "E" * 14 not in set(nodes["node_id"])


def test_landuse_report_balances_at_municipality_level() -> None:
    _, report = run_landuse(make_inputs(), LanduseParams())

    assert report["allocated"].sum() + report["unallocated"].sum() == report["census_population"].sum()
    assert set(report["method"]) == {"landuse"}


# --- contracts and determinism ----------------------------------------------------------------


@pytest.mark.parametrize("run", [run_dwellings, run_landuse])
def test_outputs_satisfy_contracts(run) -> None:
    params = DwellingsParams() if run is run_dwellings else LanduseParams()
    nodes, report = run(make_inputs(), params)

    validate(nodes.assign(run_id=RUN, cmun="28035"), get_spec("population_nodes"), cmun="28035")
    validate(report.assign(run_id=RUN), get_spec("allocation_report"), cmun="28035")


@pytest.mark.parametrize("run", [run_dwellings, run_landuse])
def test_runs_are_deterministic(run) -> None:
    params = DwellingsParams() if run is run_dwellings else LanduseParams()

    first, _ = run(make_inputs(), params)
    second, _ = run(make_inputs(), params)

    pd.testing.assert_frame_equal(pd.DataFrame(first), pd.DataFrame(second))
