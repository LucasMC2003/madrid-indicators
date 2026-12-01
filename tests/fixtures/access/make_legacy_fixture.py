"""Regenerates ``legacy_50x10.npz`` with the frozen LEGACY loop implementations.

Run once from the repository root (legacy is deleted in S11, so the fixture is the record):
``uv run python tests/fixtures/access/make_legacy_fixture.py``
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[3] / "legacy" / "src"))  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from indicator_engine.accessibility.cost_matrix import CostMatrixResult  # noqa: E402
from indicator_engine.accessibility.data_loader import HealthcareFacility  # noqa: E402
from indicator_engine.accessibility.enhanced_two_step_fca import EnhancedTwoStepFCA  # noqa: E402
from indicator_engine.accessibility.two_step_fca import TwoStepFCA  # noqa: E402

OUT = Path(__file__).with_name("legacy_50x10.npz")
OWNERSHIP = {"public": "Público (SERMAS)", "private": "Privado"}
CLASSES = [
    "Hospitales Generales",
    "Hospitales de salud mental y tratamiento de toxicomanías",
    "Otros hospitales",
]


def main() -> None:
    rng = np.random.default_rng(20261202)
    n_demand, n_supply = 50, 10
    demand_xy = rng.uniform(0, 8000, size=(n_demand, 2))
    supply_xy = rng.uniform(0, 8000, size=(n_supply, 2))
    population = rng.integers(0, 500, size=n_demand).astype(float)
    beds = rng.integers(50, 700, size=n_supply).astype(float)
    ownership = rng.choice(["public", "private"], size=n_supply)
    hospital_class = rng.choice(CLASSES, size=n_supply)
    distance = np.linalg.norm(demand_xy[:, None, :] - supply_xy[None, :, :], axis=2)

    demand_ids = [f"n{i}" for i in range(n_demand)]
    supply_ids = [f"h{j}" for j in range(n_supply)]
    cost = CostMatrixResult(distance, demand_ids, supply_ids, "euclidean", 0.0)
    demand = pd.DataFrame({"node_id": demand_ids, "population": population})
    facilities = [
        HealthcareFacility(
            facility_id=supply_ids[j],
            name=supply_ids[j],
            municipality="Test",
            facility_type=str(hospital_class[j]),
            capacity=float(beds[j]),
            geometry=None,
            coordinates=(float(supply_xy[j, 0]), float(supply_xy[j, 1])),
            ownership_type=OWNERSHIP[str(ownership[j])],
        )
        for j in range(n_supply)
    ]
    std = TwoStepFCA(catchment_threshold=3600.0).run_2sfca_analysis(facilities, demand, cost)
    enh = EnhancedTwoStepFCA(
        max_catchment_threshold=3600.0, k_facilities=3, beta_decay_parameter=1800.0
    ).run_enhanced_2sfca_analysis(facilities, demand, cost)
    np.savez(
        OUT,
        demand_xy=demand_xy,
        supply_xy=supply_xy,
        population=population,
        beds=beds,
        ownership=ownership,
        hospital_class=hospital_class,
        cost=distance,
        std_ratio=np.array([std.supply_ratios[s] for s in supply_ids]),
        std_access=np.array([std.demand_accessibility[d] for d in demand_ids]),
        enh_capacity=np.array([enh.facility_capacity_scores[s] for s in supply_ids]),
        enh_ratio=np.array([enh.supply_ratios[s] for s in supply_ids]),
        enh_access=np.array([enh.demand_accessibility[d] for d in demand_ids]),
    )


if __name__ == "__main__":
    main()
