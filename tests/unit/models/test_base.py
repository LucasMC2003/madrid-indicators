"""Model protocol, parameters from TOML and population conservation helpers (stage 2 S0)."""

from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, box

from engine.models.base import (
    ModelInputs,
    ModelOutput,
    ParamsError,
    finalize_nodes,
    load_params,
    population_gap,
)


@dataclass(frozen=True)
class DemoParams:
    k_range: tuple[int, int] = (2, 8)
    method: str = "silhouette"
    seed: int = 42


def write_config(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "demo.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_come_from_the_dataclass_when_file_is_empty(tmp_path: Path) -> None:
    params = load_params(DemoParams, write_config(tmp_path, ""))

    assert params == DemoParams()


def test_municipality_overrides_apply_on_top_of_defaults(tmp_path: Path) -> None:
    path = write_config(
        tmp_path,
        'method = "elbow"\nk_range = [2, 12]\n\n[municipalities.28035]\nk_range = [2, 8]\n',
    )

    assert load_params(DemoParams, path) == DemoParams(k_range=(2, 12), method="elbow")
    assert load_params(DemoParams, path, cmun="28035") == DemoParams(k_range=(2, 8), method="elbow")


def test_unknown_keys_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ParamsError, match="kk"):
        load_params(DemoParams, write_config(tmp_path, "kk = 3\n"))


def fine_nodes() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "node_id": ["a", "b"],
            "population": [10, 5],
            "land_use": ["V", "V"],
            "section_id": ["2803501001"] * 2,
            "area_m2": [100.0, 50.0],
        },
        geometry=[Point(0, 0), Point(10, 0)],
        crs="EPSG:25830",
    )


def inputs() -> ModelInputs:
    return ModelInputs(
        cmun="28035", fine_nodes=fine_nodes(), sections=gpd.GeoDataFrame(), boundary=box(-1, -1, 11, 1)
    )


def test_population_gap_is_zero_when_conserved() -> None:
    output = ModelOutput(nodes=fine_nodes().assign(node_id=["n1", "n2"]), regions=None, membership=None)

    assert population_gap(inputs(), output) == 0


def test_finalize_nodes_adds_run_id_and_rejects_population_loss() -> None:
    lossy = ModelOutput(nodes=fine_nodes().assign(population=[10, 4]), regions=None, membership=None)

    with pytest.raises(ValueError, match="population"):
        finalize_nodes(inputs(), lossy, run_id="0123456789ab")

    ok = finalize_nodes(inputs(), ModelOutput(fine_nodes(), None, None), run_id="0123456789ab")
    assert set(ok["run_id"]) == {"0123456789ab"}
    assert set(ok["cmun"]) == {"28035"}


def test_membership_must_cover_every_fine_node() -> None:
    membership = pd.DataFrame({"fine_node_id": ["a"], "node_id": ["n1"]})
    output = ModelOutput(
        nodes=fine_nodes().iloc[:1].assign(population=15), regions=None, membership=membership
    )

    with pytest.raises(ValueError, match="membership"):
        finalize_nodes(inputs(), output, run_id="0123456789ab")


def test_shared_carabana_inputs_match_the_legacy_csv(carabana_inputs) -> None:
    assert len(carabana_inputs.fine_nodes) == 1508
    assert carabana_inputs.fine_nodes["population"].sum() == 1615
    assert carabana_inputs.boundary.contains(carabana_inputs.fine_nodes.geometry.union_all().centroid)


def test_synthetic_inputs_are_deterministic(synthetic_inputs, request) -> None:
    again = request.getfixturevalue("synthetic_inputs")

    assert synthetic_inputs.fine_nodes.geometry.equals(again.fine_nodes.geometry)
    assert synthetic_inputs.fine_nodes["population"].sum() == 200


def test_masked_grid_excludes_the_cut_corner(masked_grid) -> None:
    assert masked_grid.mask[0, 0]
    assert not masked_grid.mask[-1, -1]
