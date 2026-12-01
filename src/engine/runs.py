"""Run identifiers and the ``model_runs`` registry (ADR-0007)."""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from engine import __version__
from engine.config import Settings
from engine.io import append_table
from engine.schemas import get_spec

RUN_ID_LENGTH = 12


def compute_run_id(
    *, model: str, params: dict[str, Any], seed: int | None, code_version: str, inputs: str
) -> str:
    """Short, stable hash of everything that determines a run's output."""
    payload = json.dumps(
        {"model": model, "params": params, "seed": seed, "code": code_version, "inputs": inputs},
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:RUN_ID_LENGTH]


@dataclass(frozen=True)
class ModelRun:
    """One registered run of a model or indicator."""

    run_id: str
    model: str
    params: dict[str, Any]
    seed: int | None
    inputs_manifest: str
    code_version: str = __version__

    @classmethod
    def create(cls, model: str, params: dict[str, Any], seed: int | None, inputs_manifest: str) -> "ModelRun":
        run_id = compute_run_id(
            model=model, params=params, seed=seed, code_version=__version__, inputs=inputs_manifest
        )
        return cls(run_id=run_id, model=model, params=params, seed=seed, inputs_manifest=inputs_manifest)


def record_run(run: ModelRun, settings: Settings | None = None) -> Path:
    """Append (or refresh) the run in the ``model_runs`` table."""
    row = pd.DataFrame(
        {
            "run_id": [run.run_id],
            "model": [run.model],
            "params_json": [json.dumps(run.params, sort_keys=True, default=str)],
            "seed": pd.array([run.seed], dtype="Int64"),
            "code_version": [run.code_version],
            "inputs_manifest": [run.inputs_manifest],
            "created": [datetime.now(UTC).isoformat()],
        }
    )
    return append_table(row, get_spec("model_runs"), key=["run_id"], settings=settings)
