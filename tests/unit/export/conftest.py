"""Shared synthetic geography for the export tests: two municipalities, four sections, two ZBS."""

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, box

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
