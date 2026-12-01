"""Geometric and population-weighted centroid models (stage 2 S4, thesis §2.1.1-2.1.2)."""

import logging

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import Point, Polygon, box

from engine.models.base import ModelInputs, finalize_nodes
from engine.models.centroids import GeometricCentroidModel, WeightedCentroidModel

CRS = "EPSG:25830"
SECTION_A = "2803501001"
SECTION_B = "2803501002"

# L shape: [0,1]x[0,2] (area 2, centroid (0.5, 1)) + [1,2]x[0,1] (area 1, centroid (1.5, 0.5)).
L_SHAPE = Polygon([(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)])
# 4x4 square with a 2x2 hole in its lower-left corner: (16·(2,2) - 4·(1,1)) / 12 = (7/3, 7/3).
SQUARE_WITH_HOLE = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)], holes=[[(0, 0), (2, 0), (2, 2), (0, 2)]])


def make_inputs(sections: dict[str, Polygon], points: list[tuple], boundary=None) -> ModelInputs:
    """``points`` are (node_id, section_id or None, x, y, population)."""
    fine = gpd.GeoDataFrame(
        {
            "node_id": [p[0] for p in points],
            "section_id": [p[1] for p in points],
            "land_use": "V",
            "population": [p[4] for p in points],
            "area_m2": 100.0,
        },
        geometry=[Point(p[2], p[3]) for p in points],
        crs=CRS,
    )
    frame = gpd.GeoDataFrame(
        {"section_id": list(sections), "cmun": "28035", "district_id": "2803501"},
        geometry=list(sections.values()),
        crs=CRS,
    )
    union = boundary if boundary is not None else frame.union_all().envelope
    return ModelInputs(cmun="28035", fine_nodes=fine, sections=frame, boundary=union)


def node_xy(output, node_id: str) -> tuple[float, float]:
    point = output.nodes.set_index("node_id").loc[node_id, "geometry"]
    return point.x, point.y


def test_geometric_centroid_of_l_shape_is_hand_computed() -> None:
    inputs = make_inputs({SECTION_A: L_SHAPE}, [("f1", SECTION_A, 0.2, 0.2, 7)])
    output = GeometricCentroidModel().run(inputs)
    x, y = node_xy(output, f"centroid-{SECTION_A}")
    assert (x, y) == pytest.approx((5 / 6, 5 / 6))


def test_geometric_centroid_accounts_for_holes() -> None:
    inputs = make_inputs({SECTION_A: SQUARE_WITH_HOLE}, [("f1", SECTION_A, 3, 3, 4)])
    output = GeometricCentroidModel().run(inputs)
    x, y = node_xy(output, f"centroid-{SECTION_A}")
    assert (x, y) == pytest.approx((7 / 3, 7 / 3))


def test_weighted_centroid_is_population_weighted_mean() -> None:
    # (0,0)·1 + (4,0)·3 + (0,8)·4 over 8 people -> (12/8, 32/8) = (1.5, 4).
    points = [
        ("f1", SECTION_A, 0, 0, 1),
        ("f2", SECTION_A, 4, 0, 3),
        ("f3", SECTION_A, 0, 8, 4),
    ]
    inputs = make_inputs({SECTION_A: box(0, 0, 10, 10)}, points)
    output = WeightedCentroidModel().run(inputs)
    assert node_xy(output, f"weighted_centroid-{SECTION_A}") == pytest.approx((1.5, 4.0))
    assert output.nodes["population"].tolist() == [8]


def test_weighted_centroid_of_empty_section_falls_back_to_geometric_centroid() -> None:
    # Section A holds people; section B has points with zero population only.
    points = [
        ("f1", SECTION_A, 1, 1, 5),
        ("f2", SECTION_B, 12, 3, 0),
        ("f3", SECTION_B, 18, 9, 0),
    ]
    sections = {SECTION_A: box(0, 0, 10, 10), SECTION_B: box(10, 0, 20, 10)}
    output = WeightedCentroidModel().run(make_inputs(sections, points))
    assert node_xy(output, f"weighted_centroid-{SECTION_B}") == pytest.approx((15.0, 5.0))
    assert node_xy(output, f"weighted_centroid-{SECTION_A}") == pytest.approx((1.0, 1.0))


def test_section_without_fine_nodes_still_gets_a_zero_population_node() -> None:
    sections = {SECTION_A: box(0, 0, 10, 10), SECTION_B: box(10, 0, 20, 10)}
    inputs = make_inputs(sections, [("f1", SECTION_A, 1, 1, 5)])
    output = WeightedCentroidModel().run(inputs)
    nodes = output.nodes.set_index("node_id")
    assert nodes.loc[f"weighted_centroid-{SECTION_B}", "population"] == 0
    assert node_xy(output, f"weighted_centroid-{SECTION_B}") == pytest.approx((15.0, 5.0))


@pytest.mark.parametrize("model_cls", [GeometricCentroidModel, WeightedCentroidModel])
def test_population_is_conserved_and_finalize_passes(model_cls) -> None:
    points = [
        ("f1", SECTION_A, 1, 1, 5),
        ("f2", SECTION_A, 2, 2, 6),
        ("f3", SECTION_B, 12, 3, 9),
        ("f4", None, 30, 30, 4),  # outside every section
    ]
    sections = {SECTION_A: box(0, 0, 10, 10), SECTION_B: box(10, 0, 20, 10)}
    inputs = make_inputs(sections, points)
    output = model_cls().run(inputs)
    nodes = finalize_nodes(inputs, output, run_id="abcdef012345")
    assert int(nodes["population"].sum()) == 24
    assert nodes["population"].dtype.kind == "i"


@pytest.mark.parametrize("model_cls", [GeometricCentroidModel, WeightedCentroidModel])
def test_membership_is_complete_and_points_to_existing_nodes(model_cls) -> None:
    points = [("f1", SECTION_A, 1, 1, 5), ("f2", SECTION_B, 12, 3, 9), ("f3", None, 2, 2, 1)]
    sections = {SECTION_A: box(0, 0, 10, 10), SECTION_B: box(10, 0, 20, 10)}
    output = model_cls().run(make_inputs(sections, points))
    membership = output.membership
    assert sorted(membership["fine_node_id"]) == ["f1", "f2", "f3"]
    assert set(membership["node_id"]) <= set(output.nodes["node_id"])
    by_fine = membership.set_index("fine_node_id")["node_id"]
    prefix = model_cls().name
    assert by_fine["f1"] == f"{prefix}-{SECTION_A}"
    assert by_fine["f2"] == f"{prefix}-{SECTION_B}"
    assert by_fine["f3"] == f"{prefix}-{SECTION_A}"  # missing section_id -> point in polygon


def test_node_ids_names_and_params() -> None:
    assert GeometricCentroidModel().name == "centroid"
    assert WeightedCentroidModel().name == "weighted_centroid"
    assert GeometricCentroidModel().params is not None


def test_points_outside_every_section_go_to_nearest_and_are_counted(caplog) -> None:
    points = [("f1", SECTION_A, 1, 1, 5), ("f2", None, 25, 5, 3), ("f3", SECTION_A, 19, 5, 2)]
    sections = {SECTION_A: box(0, 0, 10, 10), SECTION_B: box(10, 0, 20, 10)}
    with caplog.at_level(logging.WARNING, logger="engine.models.centroids"):
        output = GeometricCentroidModel().run(make_inputs(sections, points))
    by_fine = output.membership.set_index("fine_node_id")["node_id"]
    assert by_fine["f2"] == f"centroid-{SECTION_B}"
    # f3 claims section A but lies in B's polygon: the declared section_id wins.
    assert by_fine["f3"] == f"centroid-{SECTION_A}"
    assert any("1 fine nodes outside every section" in r.message for r in caplog.records)


def test_regions_are_section_polygons_clipped_to_boundary() -> None:
    sections = {SECTION_A: box(0, 0, 10, 10)}
    inputs = make_inputs(sections, [("f1", SECTION_A, 1, 1, 5)], boundary=box(0, 0, 6, 10))
    output = GeometricCentroidModel().run(inputs)
    region = output.regions.set_index("node_id").loc[f"centroid-{SECTION_A}", "geometry"]
    assert region.area == pytest.approx(60.0)
    node = output.nodes.set_index("node_id").loc[f"centroid-{SECTION_A}"]
    assert node["area_m2"] == pytest.approx(60.0)
    assert node_xy(output, f"centroid-{SECTION_A}") == pytest.approx((3.0, 5.0))


@pytest.mark.parametrize("model_cls", [GeometricCentroidModel, WeightedCentroidModel])
def test_runs_are_deterministic(model_cls) -> None:
    rng = np.random.default_rng(3)
    xy = rng.uniform(0, 20, size=(30, 2))
    points = [(f"f{i:02d}", None, x, y, int(rng.integers(0, 9))) for i, (x, y) in enumerate(xy)]
    sections = {SECTION_A: box(0, 0, 10, 20), SECTION_B: box(10, 0, 20, 20)}
    first = model_cls().run(make_inputs(sections, points))
    second = model_cls().run(make_inputs(sections, points))
    assert first.nodes.equals(second.nodes)
    assert first.membership.equals(second.membership)


def test_carabana_is_one_node_with_all_people(carabana_inputs) -> None:
    for model in (GeometricCentroidModel(), WeightedCentroidModel()):
        output = model.run(carabana_inputs)
        assert len(output.nodes) == 1
        assert int(output.nodes["population"].iloc[0]) == 1615
        assert len(output.membership) == len(carabana_inputs.fine_nodes) == 1508
        finalize_nodes(carabana_inputs, output, run_id="abcdef012345")
