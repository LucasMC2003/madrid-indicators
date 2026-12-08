"""Catastro CAT adapter, written from the official spec (plan S3, ADR-0004).

Expected values below were read directly from the fixed-width fixture lines
(`tests/fixtures/raw/28035U_sample.CAT`) at the positions of `catastro_fin_cat_2006.pdf`,
not from the code under test. The fixture keeps the layout, areas, uses and years of three Carabaña
parcels, but its cadastral references, addresses, property ids and coordinates are synthetic: the
Catastro licence does not allow publishing the original records (docs/LICENSING.md).
"""

from pathlib import Path

import pandas as pd
import pytest

from engine.io import validate
from engine.schemas import get_spec
from engine.sources.cadastre_cat import (
    CatFormatError,
    derive_parcel_attributes,
    municipality_codes,
    parse_cat,
)

FIXTURE = Path(__file__).parents[2] / "fixtures" / "raw" / "28035U_sample.CAT"


@pytest.fixture(scope="module")
def parsed() -> tuple[pd.DataFrame, pd.DataFrame]:
    return parse_cat(FIXTURE, cmun="28035")


def test_parcels_have_spec_fields(parsed) -> None:
    parcels, _ = parsed
    row = parcels.set_index("refcat").loc["9000001XX0000A"]

    assert row["cmun"] == "28035"
    assert row["source"] == "U"
    assert row["land_area_m2"] == 4097
    assert row["built_area_m2"] == 7984
    assert row["x"] == pytest.approx(480123.51)
    assert row["y"] == pytest.approx(4456098.71)


def test_parcel_count_and_refcat_format(parsed) -> None:
    parcels, _ = parsed

    assert sorted(parcels["refcat"]) == ["9000001XX0000A", "9000002XX0000B", "9000003XX0000C"]


def test_units_have_spec_fields(parsed) -> None:
    _, units = parsed
    unit = units.set_index(["refcat", "unit_seq"]).loc[("9000003XX0000C", 1)]

    assert unit["unit_class"] == "UR"
    assert unit["use_code"] == "V"
    assert unit["built_area_m2"] == 141
    assert unit["year_built"] == 1940


def test_unit_count(parsed) -> None:
    _, units = parsed

    assert len(units) == 7


def test_tables_satisfy_their_contracts(parsed) -> None:
    parcels, units = parsed

    validate(parcels, get_spec("cadastral_parcels"), cmun="28035")
    validate(units, get_spec("cadastral_units"), cmun="28035")


def test_dwellings_are_residential_units_per_parcel(parsed) -> None:
    parcels, units = parsed

    attrs = derive_parcel_attributes(parcels, units).set_index("refcat")

    assert attrs.loc["9000001XX0000A", "dwellings"] == 3
    assert attrs.loc["9000002XX0000B", "dwellings"] == 0
    assert attrs.loc["9000003XX0000C", "dwellings"] == 1
    assert attrs.loc["9000001XX0000A", "residential_area_m2"] == 70 + 69 + 66
    assert attrs.loc["9000001XX0000A", "dominant_use"] == "A"
    validate(attrs.reset_index(), get_spec("parcel_attributes"), cmun="28035")


def test_municipality_mismatch_is_reported() -> None:
    with pytest.raises(CatFormatError, match="28004"):
        parse_cat(FIXTURE, cmun="28004")


def test_malformed_line_length_is_reported(tmp_path: Path) -> None:
    broken = tmp_path / "28035U_broken.CAT"
    broken.write_bytes(FIXTURE.read_bytes().replace(b"\r\n", b"\r\nX", 1))

    with pytest.raises(CatFormatError, match="999"):
        parse_cat(broken, cmun="28035")


def test_file_named_with_another_dgc_code_is_rejected(tmp_path: Path) -> None:
    """File names carry the Catastro (DGC) code; Madrid is 28900 in Catastro but 28079 in INE."""
    renamed = tmp_path / "28900U_17012025.CAT"
    renamed.write_bytes(FIXTURE.read_bytes())

    with pytest.raises(CatFormatError, match="DGC"):
        parse_cat(renamed, cmun="28035")


def test_municipality_codes_map_dgc_file_codes_to_ine(tmp_path: Path) -> None:
    (tmp_path / "28035U_17012025.CAT").write_bytes(FIXTURE.read_bytes())

    codes = municipality_codes(tmp_path)

    assert codes.to_dict("records") == [
        {"dgc": "28035", "ine": "28035", "path": tmp_path / "28035U_17012025.CAT", "source": "U"}
    ]


def test_dominant_use_ties_are_broken_by_use_code() -> None:
    parcels = pd.DataFrame({"refcat": ["AAAAAAAAAAAAAA"], "cmun": ["28035"]})
    units = pd.DataFrame(
        {"refcat": ["AAAAAAAAAAAAAA"] * 2, "use_code": ["V", "A"], "built_area_m2": [50.0, 50.0]}
    )

    attrs = derive_parcel_attributes(parcels, units)

    assert attrs["dominant_use"].item() == "A"


def test_implausible_construction_year_is_null(tmp_path: Path) -> None:
    """Alcobendas 4965806VK4846S unit 223 carries year 0187 (a typo in the source; DATA.md)."""
    lines = FIXTURE.read_bytes().decode("iso-8859-1").split("\r\n")
    target = next(i for i, line in enumerate(lines) if line.startswith("15") and line[371:375] == "1940")
    lines[target] = lines[target][:371] + "0187" + lines[target][375:]
    corrupted = tmp_path / "28035U_typo.CAT"
    corrupted.write_bytes("\r\n".join(lines).encode("iso-8859-1"))

    _, units = parse_cat(corrupted, cmun="28035")

    assert units["year_built"].isna().sum() == 1
    validate(units, get_spec("cadastral_units"), cmun="28035")
