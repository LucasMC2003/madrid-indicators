"""Census 2021 by section and INE padrón by municipality (plan S4b)."""

from pathlib import Path

import pytest

from engine.io import validate
from engine.schemas import get_spec
from engine.sources.census import CensusFormatError, read_municipal_population, read_section_population

FIXTURES = Path(__file__).parents[2] / "fixtures" / "raw"
CENSO = FIXTURES / "censo_2021_sample.csv"
PADRON = FIXTURES / "padron_sample.csv"


def test_section_population_reads_section_rows() -> None:
    sections = read_section_population(CENSO)

    assert sections.set_index("section_id")["population"].to_dict() == {
        "2800101001": 54,
        "2803501001": 2166,
    }
    assert set(sections["year"]) == {2021}
    validate(sections, get_spec("section_population"))


def test_census_rows_report_population_not_assigned_to_a_section() -> None:
    munis = read_municipal_population(CENSO, PADRON)

    carabana = munis.query("cmun == '28035' and source == 'censo'").iloc[0]
    assert carabana["year"] == 2021
    assert carabana["population"] == 2169
    assert carabana["section_total"] == 2166
    assert carabana["unassigned"] == 3


def test_padron_rows_parse_thousands_separator_and_skip_province_and_blanks() -> None:
    munis = read_municipal_population(CENSO, PADRON)
    padron = munis.query("source == 'padron'")

    assert padron.query("cmun == '28035' and year == 2024")["population"].item() == 2352
    assert set(padron["cmun"]) == {"28001", "28035"}
    assert 1997 not in set(padron["year"])
    assert padron["section_total"].isna().all()
    validate(munis, get_spec("municipal_population"))


def test_unrecognized_census_row_is_reported(tmp_path: Path) -> None:
    broken = tmp_path / "censo.csv"
    broken.write_text(CENSO.read_text(encoding="utf-8") + ";;Sección desconocida;12;\n", encoding="utf-8")

    with pytest.raises(CensusFormatError, match="desconocida"):
        read_section_population(broken)


@pytest.mark.data
def test_full_census_and_padron(raw_dir: Path) -> None:
    sections = read_section_population(raw_dir / "Censo_2021.csv")
    munis = read_municipal_population(
        raw_dir / "Censo_2021.csv", raw_dir / "ine_poblacion_municipal" / "poblacion.csv"
    )

    censo = munis.query("source == 'censo'")
    assert len(sections) == 4417
    assert len(censo) == 179
    # The file's regional total is 6,726,639: 24 people are not assigned to any municipality.
    assert censo["population"].sum() == 6_726_615
    assert (censo["unassigned"] >= 0).all()
    validate(sections, get_spec("section_population"))
    validate(munis, get_spec("municipal_population"))
