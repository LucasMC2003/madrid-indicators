"""Hospital capacity from CNH 2025 + regional registry, joined through a reviewed crosswalk.

Fixtures are real rows: CNH 2025 (Fuenlabrada 413 beds, Quirónsalud Sur 81, HM Rivas 51, one hospital
in Navarra) and the Comunidad de Madrid registry rows of CH0086 (69 services) and CH0084 (57).
"""

from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point

from engine.sources.hospital_capacity import (
    hospital_attributes,
    propose_cnh_crosswalk,
    read_cnh,
    read_registry,
)

FIXTURES = Path(__file__).parents[2] / "fixtures" / "raw" / "facilities"


@pytest.fixture(scope="module")
def cnh() -> pd.DataFrame:
    return read_cnh(FIXTURES / "CNH_sample.xlsx")


@pytest.fixture(scope="module")
def registry() -> pd.DataFrame:
    return read_registry(FIXTURES / "registry_sample.csv")


def test_cnh_keeps_madrid_hospitals_with_ine_cmun(cnh: pd.DataFrame) -> None:
    rows = cnh.set_index("ccn")

    assert sorted(cnh["cmun"]) == ["28007", "28058", "28123"]
    assert rows.loc["1328000071", "beds"] == 413
    assert rows.loc["1328000071", "ownership"] == "public"
    assert rows.loc["1328000070", "ownership"] == "private"
    assert rows.loc["1328000070", "hospital_class"] == "Hospitales Generales"


def test_registry_counts_services_and_drops_entity_ids(registry: pd.DataFrame) -> None:
    rows = registry.set_index("registry_code")

    assert rows.loc["CH0086", "n_services"] == 69
    assert rows.loc["CH0084", "n_services"] == 57
    assert "NIF" not in registry.columns


def _hospitals(rows: list[tuple[str, str, str, str]]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "facility_id": [r[0] for r in rows],
            "name": [r[1] for r in rows],
            "cmun": [r[2] for r in rows],
            "address": [r[3] for r in rows],
        },
        geometry=[Point(0, 0)] * len(rows),
        crs="EPSG:25830",
    )


def test_crosswalk_prefers_exact_address_over_name(cnh: pd.DataFrame) -> None:
    hospitals = _hospitals(
        [("hospital:x", "HOSPITAL UNIVERSITARIO RIVAS", "28123", "Avenida José Hierro, 94")]
    )

    proposal = propose_cnh_crosswalk(hospitals, cnh)

    row = proposal.iloc[0]
    assert row["ccn"] == "1328026468"
    assert row["method"] == "address"


def test_crosswalk_accepts_strong_name_match_and_flags_it_for_review(cnh: pd.DataFrame) -> None:
    hospitals = _hospitals([("hospital:CH0084", "HOSPITAL QUIRONSALUD SUR", "28007", "Calle Inexistente 1")])

    row = propose_cnh_crosswalk(hospitals, cnh).iloc[0]

    assert row["ccn"] == "1328000070"
    assert row["method"] == "name"
    assert "REVIEW" in row["note"]


def test_crosswalk_leaves_weak_matches_empty(cnh: pd.DataFrame) -> None:
    hospitals = _hospitals(
        [("hospital:CH0067", "HOSPITAL VIRGEN DE LA PALOMA", "28058", "Calle de la Loma, 1")]
    )

    row = propose_cnh_crosswalk(hospitals, cnh).iloc[0]

    assert pd.isna(row["ccn"])
    assert row["method"] == "none"


def test_attributes_join_capacity_ownership_type_and_services(cnh, registry) -> None:
    crosswalk = pd.DataFrame(
        {
            "facility_id": ["hospital:CH0086", "hospital:CH0084", "hospital:CH9999"],
            "ccn": ["1328000071", "1328000070", None],
        }
    )

    attrs, report = hospital_attributes(crosswalk, cnh, registry)

    rows = attrs.set_index("facility_id")
    assert rows.loc["hospital:CH0086", "capacity"] == 413
    assert rows.loc["hospital:CH0086", "ownership"] == "public"
    assert rows.loc["hospital:CH0086", "subtype"] == "Hospitales Generales"
    assert rows.loc["hospital:CH0086", "n_services"] == 69
    assert rows.loc["hospital:CH0084", "cnh_ccn"] == "1328000070"
    assert "hospital:CH9999" not in rows.index
    assert report["crosswalk_without_ccn"] == ["hospital:CH9999"]


def test_crosswalk_pointing_to_unknown_ccn_is_reported(cnh, registry) -> None:
    crosswalk = pd.DataFrame({"facility_id": ["hospital:CH0086"], "ccn": ["1328999999"]})

    _, report = hospital_attributes(crosswalk, cnh, registry)

    assert report["crosswalk_ccn_not_in_cnh"] == ["1328999999"]


def test_cnh_hospitals_without_a_point_are_reported(cnh, registry) -> None:
    crosswalk = pd.DataFrame({"facility_id": ["hospital:CH0086"], "ccn": ["1328000071"]})

    _, report = hospital_attributes(crosswalk, cnh, registry)

    assert report["cnh_without_facility"] == ["1328000070", "1328026468"]
