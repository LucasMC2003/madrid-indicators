"""Statistical disclosure control of the 250 m grid (ADR-0009)."""

import pandas as pd
import pytest

from engine.export.disclosure import band, cell_ids, round_to_base, suppress_cells


def test_round_to_base_rounds_half_up_to_multiples_of_five():
    assert round_to_base(pd.Series([10, 12, 13, 17, 18, 1002])).tolist() == [10, 10, 15, 15, 20, 1000]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (10, "10-49"),
        (45, "10-49"),
        (50, "50-99"),
        (100, "100-249"),
        (250, "250-499"),
        (999, "500-999"),
        (1000, "1000+"),
    ],
)
def test_band(value, expected):
    assert band(pd.Series([value])).iloc[0] == expected


def test_cell_ids_use_the_lower_left_corner_of_250m_cells():
    ids = cell_ids(pd.Series([440_124.0, 440_250.0]), pd.Series([4_474_999.9, 4_475_000.0]))
    assert ids.tolist() == ["E440000N4474750", "E440250N4475000"]


def _nodes(rows):
    return pd.DataFrame(rows, columns=["cell_id", "section_id", "cmun", "population", "dwellings"])


def test_primary_suppression_below_ten_people_or_three_dwellings():
    nodes = _nodes(
        [
            ("A", "s1", "28001", 400, 100),
            ("B", "s1", "28001", 9, 4),
            ("C", "s1", "28001", 50, 2),
            ("D", "s1", "28001", 300, 80),
        ]
    )
    cells = suppress_cells(nodes)
    assert set(cells.loc[cells["suppressed"], "cell_id"]) >= {"B", "C"}
    assert not cells.set_index("cell_id").loc["A", "suppressed"]


def test_a_single_suppressed_cell_gets_a_complementary_suppression():
    nodes = _nodes(
        [("A", "s1", "28001", 400, 100), ("B", "s1", "28001", 300, 80), ("C", "s1", "28001", 7, 3)]
    )
    cells = suppress_cells(nodes).set_index("cell_id")
    assert cells.loc["C", "suppressed"]
    assert cells.loc["B", "suppressed"]  # smallest published cell of the section
    assert not cells.loc["A", "suppressed"]


def test_suppressed_cells_cannot_be_recovered_by_differencing_section_or_municipality_totals():
    nodes = _nodes(
        [
            ("A", "s1", "28001", 400, 100),
            ("B", "s1", "28001", 300, 80),
            ("C", "s1", "28001", 7, 3),
            ("C", "s2", "28001", 1, 1),
            ("D", "s2", "28001", 120, 40),
            ("E", "s2", "28001", 60, 20),
            ("F", "s3", "28002", 500, 150),
            ("G", "s3", "28002", 4, 1),
            ("H", "s4", "28002", 200, 60),
            ("I", "s4", "28002", 3, 2),
            ("J", "s4", "28002", 90, 30),
        ]
    )
    cells = suppress_cells(nodes)
    suppressed = set(cells.loc[cells["suppressed"], "cell_id"])
    for key in ("section_id", "cmun"):
        for _, group in nodes[nodes["population"] > 0].groupby(key):
            hidden = set(group["cell_id"]) & suppressed
            published = set(group["cell_id"]) - suppressed
            # a published total minus the published cells never isolates exactly one hidden cell
            assert len(hidden) != 1 or not published, (key, group)


def test_published_cells_carry_rounded_population_and_band():
    nodes = _nodes(
        [("A", "s1", "28001", 412, 100), ("B", "s1", "28001", 301, 80), ("A", "s1", "28001", 1, 1)]
    )
    cells = suppress_cells(nodes).set_index("cell_id")
    assert cells.loc["A", "population_est"] == 415
    assert cells.loc["A", "band"] == "250-499"
    assert cells.loc["A", "cmun"] == "28001"
