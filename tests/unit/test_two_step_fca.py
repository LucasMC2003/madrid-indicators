"""Unit tests for the standard and enhanced 2SFCA indicators.

REFACTOR_SPEC guarantees #11-#12, plus the multi-criteria capacity score of
thesis §4.4 (facility type factor f_t and hospital-type weights).
"""

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from indicator_engine.accessibility.cost_matrix import CostMatrixResult
from indicator_engine.accessibility.data_loader import HealthcareDataLoader, HealthcareFacility
from indicator_engine.accessibility.enhanced_two_step_fca import EnhancedTwoStepFCA
from indicator_engine.accessibility.two_step_fca import TwoStepFCA
from shapely.geometry import Point

THRESHOLD = 1000.0

# 4 demand points (rows) x 3 facilities (columns), metres.
DISTANCES = np.array(
    [
        [100.0, 900.0, 2000.0],
        [500.0, 1500.0, 300.0],
        [2000.0, 800.0, 700.0],
        [1200.0, 1100.0, 1300.0],
    ]
)
POPULATION = [100, 200, 300, 400]
CAPACITY = [10.0, 20.0, 30.0]


def make_facility(fid: str, capacity: float, **extra: str) -> HealthcareFacility:
    return HealthcareFacility(
        facility_id=fid,
        name=fid,
        municipality="Test",
        facility_type=extra.pop("facility_type", "hospital"),
        capacity=capacity,
        geometry=Point(0, 0),
        coordinates=(0.0, 0.0),
        **extra,
    )


@pytest.fixture
def facilities() -> list[HealthcareFacility]:
    return [make_facility(f"h{j}", c) for j, c in enumerate(CAPACITY)]


@pytest.fixture
def demand() -> pd.DataFrame:
    return pd.DataFrame({"node_id": [f"n{i}" for i in range(4)], "population": POPULATION})


@pytest.fixture
def cost_matrix() -> CostMatrixResult:
    return CostMatrixResult(
        cost_matrix=DISTANCES,
        demand_ids=[f"n{i}" for i in range(4)],
        supply_ids=["h0", "h1", "h2"],
        method="euclidean",
        processing_time=0.0,
    )


# --- #11 standard 2SFCA, hand-computed --------------------------------------
# R_0 = 10 / (100 + 200) ; R_1 = 20 / (100 + 300) ; R_2 = 30 / (200 + 300)
# A_n0 = R_0 + R_1 ; A_n1 = R_0 + R_2 ; A_n2 = R_1 + R_2 ; A_n3 = 0
EXPECTED_RATIOS = {"h0": 10 / 300, "h1": 20 / 400, "h2": 30 / 500}
EXPECTED_ACCESS = {
    "n0": 10 / 300 + 20 / 400,
    "n1": 10 / 300 + 30 / 500,
    "n2": 20 / 400 + 30 / 500,
    "n3": 0.0,
}


def test_standard_2sfca_matches_hand_computed_ratios(facilities, demand, cost_matrix) -> None:
    result = TwoStepFCA(catchment_threshold=THRESHOLD).run_2sfca_analysis(facilities, demand, cost_matrix)

    assert result.supply_ratios == pytest.approx(EXPECTED_RATIOS)


def test_standard_2sfca_matches_hand_computed_accessibility(facilities, demand, cost_matrix) -> None:
    result = TwoStepFCA(catchment_threshold=THRESHOLD).run_2sfca_analysis(facilities, demand, cost_matrix)

    assert result.demand_accessibility == pytest.approx(EXPECTED_ACCESS)


# --- #12 enhanced 2SFCA reduces to standard 2SFCA ----------------------------


def test_enhanced_2sfca_without_decay_or_weights_equals_standard(facilities, demand, cost_matrix) -> None:
    """beta -> inf (W = 1), k = all facilities, S*_j = S_j  =>  A*_i = A_i."""
    enhanced = EnhancedTwoStepFCA(
        max_catchment_threshold=THRESHOLD,
        k_facilities=len(facilities),
        beta_decay_parameter=1e12,
        capacity_metric_weights={"beds": 1.0, "type_factor": 0.0},
    )

    result = enhanced.run_enhanced_2sfca_analysis(facilities, demand, cost_matrix)

    assert result.demand_accessibility == pytest.approx(EXPECTED_ACCESS)


def test_gaussian_decay_is_one_at_origin_and_e_minus_half_at_beta() -> None:
    model = EnhancedTwoStepFCA(beta_decay_parameter=1800.0)

    assert model.gaussian_decay_function(0.0) == pytest.approx(1.0)
    assert model.gaussian_decay_function(1800.0) == pytest.approx(np.exp(-0.5))


# --- multi-criteria capacity score S*_j = f_t * sum(w_m * c_jm) --------------


def test_public_hospital_capacity_is_weighted_above_private() -> None:
    model = EnhancedTwoStepFCA()
    public = make_facility("pub", 300.0, ownership_type="Público (SERMAS)")
    private = make_facility("priv", 300.0, ownership_type="Privado")

    ratio = model.calculate_weighted_capacity_score(public) / model.calculate_weighted_capacity_score(private)

    assert ratio == pytest.approx(1.2)


def _loader_without_raw_files(tmp_path) -> HealthcareDataLoader:
    """The legacy constructor requires Raw-data files to exist; create empty placeholders."""
    for relative in ["hospital/hospital.shp", "centrossalud/centrosalud.shp", "hospitales_capacidad.csv"]:
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).touch()
    return HealthcareDataLoader(raw_data_path=str(tmp_path))


def test_loader_carries_ownership_and_hospital_type_from_capacity_table(tmp_path) -> None:
    hospitals = gpd.GeoDataFrame(
        {
            "CODIGO": ["1"],
            "DESCR": ["Hospital Universitario de Fuenlabrada"],
            "MUNICIPIO": ["Fuenlabrada"],
            "capacity": [611],
            "titularidad": ["Público (SERMAS)"],
            "tipo_centro": ["Hospitales Generales"],
        },
        geometry=[Point(430000, 4460000)],
        crs="EPSG:25830",
    )

    [facility] = _loader_without_raw_files(tmp_path).create_healthcare_facilities(
        hospitals, facility_type="hospital"
    )

    assert facility.ownership_type == "Público (SERMAS)"
    assert facility.facility_type == "Hospitales Generales"
