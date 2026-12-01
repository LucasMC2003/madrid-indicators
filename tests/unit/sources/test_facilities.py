"""Facilities: hospitals (+ curated capacity), health centres, pharmacies, schools (plan S4e)."""

from pathlib import Path

import pandas as pd
import pytest

from engine.io import validate
from engine.schemas import get_spec
from engine.sources._geo import repair_mojibake
from engine.sources.facilities import FacilitySources, read_facilities

FIXTURES = Path(__file__).parents[2] / "fixtures" / "raw" / "facilities"
REFERENCE = Path(__file__).parents[3] / "reference" / "hospitales_capacidad.csv"


@pytest.fixture(scope="module")
def sources() -> FacilitySources:
    return FacilitySources(
        hospitals=FIXTURES / "hospital.shp",
        health_centres=FIXTURES / "centrosalud.shp",
        pharmacies=FIXTURES / "farmacias.shp",
        public_schools=FIXTURES / "educapu.shp",
        private_schools=FIXTURES / "educapr.shp",
        hospital_capacity=REFERENCE,
    )


@pytest.fixture(scope="module")
def facilities(sources: FacilitySources) -> pd.DataFrame:
    table, _ = read_facilities(sources)
    return table


def test_all_kinds_are_present_and_satisfy_contract(facilities) -> None:
    assert set(facilities["kind"]) == {"hospital", "health_centre", "pharmacy", "school"}
    validate(facilities, get_spec("facilities"))


def test_hospital_capacity_is_joined_by_facility_id(facilities) -> None:
    hospitals = facilities[facilities["kind"] == "hospital"].set_index("facility_id")

    fuenlabrada = hospitals.loc["hospital:CH0086"]
    assert fuenlabrada["capacity"] == 611
    assert fuenlabrada["ownership"] == "Público (SERMAS)"
    assert fuenlabrada["subtype"] == "Hospitales Generales"
    assert hospitals.loc["hospital:CH0084", "ownership"] == "Privado"


def test_hospital_without_code_gets_stable_name_based_id(facilities) -> None:
    ids = set(facilities.loc[facilities["kind"] == "hospital", "facility_id"])

    assert "hospital:28123:hospital-universitario-rivas" in ids


def test_report_lists_hospitals_without_capacity_and_unmatched_curated_rows(sources) -> None:
    _, report = read_facilities(sources)

    assert report["hospitals_without_capacity"] == ["hospital:28123:hospital-universitario-rivas"]
    assert report["curated_rows_without_point"] == ["hospital:CH0052", "hospital:CH0080"]


def test_duplicate_pharmacy_codes_are_dropped_and_reported(sources, facilities) -> None:
    _, report = read_facilities(sources)

    assert (facilities["facility_id"] == "pharmacy:03011").sum() == 1
    assert report["duplicates_dropped"] == {"pharmacy": 1}


def test_schools_carry_ownership_from_their_layer(facilities) -> None:
    schools = facilities[facilities["kind"] == "school"]

    assert set(schools["ownership"]) == {"public", "private"}


def test_mojibake_is_repaired_in_names(facilities) -> None:
    names = " ".join(facilities["name"])

    assert "Ã" not in names


def test_repair_mojibake_keeps_correct_text() -> None:
    values = pd.Series(["El Ã\x81lamo", "El Álamo", "Calle 6", None, "Hospital ‘Rivas’"])

    repaired = repair_mojibake(values)

    assert repaired[[0, 1, 2, 4]].tolist() == ["El Álamo", "El Álamo", "Calle 6", "Hospital ‘Rivas’"]
    assert pd.isna(repaired[3])


@pytest.mark.data
def test_full_region(raw_dir: Path) -> None:
    sources = FacilitySources.from_raw_dir(raw_dir, hospital_capacity=REFERENCE)

    table, report = read_facilities(sources)

    assert table["kind"].value_counts().to_dict() == {
        "pharmacy": 2940,
        "school": 3827,
        "health_centre": 265,
        "hospital": 92,
    }
    assert report["curated_rows_without_point"] == []
    validate(table, get_spec("facilities"))
