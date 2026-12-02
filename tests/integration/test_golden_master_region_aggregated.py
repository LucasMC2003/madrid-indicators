"""Golden master of K-means and SCHAC2 on the real region (plan stage 3, T0c).

Pins the pre-T0c results of the 178 municipalities of the region-wide K-means run (Madrid included, from the
T0b spike; Carabaña runs with its own thesis parameters and has its own golden masters), so a speed-up cannot
change them silently. The digests were written by the pre-T0c code; generating Madrid took ~55 min.

Each output is reduced to a digest: the exact membership of every fine node and the population of every
node, plus nucleus coordinates (1 µm) and region areas (1 mm²).

- Default: a sample of municipalities across sizes (``SAMPLE``), a few minutes.
- ``ENGINE_GOLDEN_ALL=1``: every pinned municipality (~4 min after T0c).
- ``ENGINE_GOLDEN_WRITE=1`` (with ``ENGINE_GOLDEN_CMUNS=28001,28002,...``): (re)write digests from the current
  code; only when a result change is justified and recorded in ``docs/CHANGELOG.md``.
"""

import hashlib
import json
import os
from pathlib import Path

import pytest

from engine.config import Settings
from engine.model_pipeline import (
    AGGREGATED,
    FINE_DEFAULT,
    _params,
    _read_nodes,
    boundary_of,
    latest_runs,
    load_dasymetric_inputs,
)
from engine.models.base import ModelInputs, ModelOutput

pytestmark = [pytest.mark.data, pytest.mark.slow]

DIGESTS = Path(__file__).parent.parent / "fixtures" / "region" / "aggregated_digests.json"
MODELS = ("kmeans", "schac2")
# Across populated-node counts, up to 28065 (14,304 nodes); Madrid is checked with ENGINE_GOLDEN_ALL=1.
SAMPLE = ("28001", "28007", "28006", "28058", "28074", "28092", "28065")
COORD_DECIMALS = 6
AREA_DECIMALS = 6


def digest(output: ModelOutput) -> str:
    """SHA-256 of the canonical form of a model output."""
    members = output.membership
    membership = sorted(zip(members["fine_node_id"].astype(str), members["node_id"].astype(str), strict=True))
    nodes = sorted(
        (
            str(row.node_id),
            int(row.population),
            round(float(row.geometry.x), COORD_DECIMALS),
            round(float(row.geometry.y), COORD_DECIMALS),
            round(float(row.area_m2), AREA_DECIMALS),
        )
        for row in output.nodes.itertuples()
    )
    canonical = json.dumps({"membership": membership, "nodes": nodes}, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def model_inputs(cmun: str, settings: Settings) -> ModelInputs:
    fine_run = latest_runs(cmun, settings=settings)[FINE_DEFAULT]
    return ModelInputs(
        cmun=cmun,
        fine_nodes=_read_nodes(fine_run, cmun, settings),
        sections=load_dasymetric_inputs(cmun, settings).sections,
        boundary=boundary_of(cmun, settings),
        fine_run_id=fine_run,
    )


def run_model(name: str, inputs: ModelInputs) -> ModelOutput:
    """The model with the pipeline's parameters (``config/<model>.toml`` with per-municipality overrides)."""
    params_cls, model_cls = AGGREGATED[name]
    return model_cls(_params(params_cls, inputs.cmun, None)).run(inputs)


def pinned() -> dict[str, dict[str, str]]:
    return json.loads(DIGESTS.read_text()) if DIGESTS.exists() else {}


def municipalities() -> list[str]:
    if os.environ.get("ENGINE_GOLDEN_CMUNS"):
        return os.environ["ENGINE_GOLDEN_CMUNS"].split(",")
    if os.environ.get("ENGINE_GOLDEN_ALL"):
        return sorted(pinned())
    return list(SAMPLE)


@pytest.fixture(scope="module")
def settings(raw_dir) -> Settings:  # noqa: ARG001 - raw_dir skips the module when the data is missing
    return Settings()


@pytest.mark.parametrize("cmun", municipalities())
def test_aggregated_models_reproduce_the_pinned_results(cmun: str, settings: Settings) -> None:
    inputs = model_inputs(cmun, settings)
    actual = {name: digest(run_model(name, inputs)) for name in MODELS}
    if os.environ.get("ENGINE_GOLDEN_WRITE"):
        digests = pinned()
        digests[cmun] = actual
        DIGESTS.parent.mkdir(parents=True, exist_ok=True)
        DIGESTS.write_text(json.dumps(dict(sorted(digests.items())), indent=1) + "\n")
        return
    assert actual == pinned()[cmun]
