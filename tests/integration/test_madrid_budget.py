"""Time and memory budget of K-means and SCHAC2 on Madrid capital (plan stage 3, T0c).

Madrid (28079) has 122,061 populated fine nodes. Before T0c K-means took 3,480 s and 3.8 GB there; after T0c
it takes ~90 s and ~1.8 GB, SCHAC2 ~73 s and ~2.2 GB (M-series laptop, ``OMP_NUM_THREADS=1``). The budget
leaves ~3x headroom for slower machines. Each model runs in its own process so the peak RSS is its own.

Opt-in like the stage 2 end-to-end test:
``ENGINE_E2E=1 uv run pytest tests/integration/test_madrid_budget.py``.
"""

import json
import os
import subprocess
import sys

import pytest

pytestmark = [
    pytest.mark.data,
    pytest.mark.slow,
    pytest.mark.skipif(os.environ.get("ENGINE_E2E") != "1", reason="set ENGINE_E2E=1 (Madrid; minutes)"),
]

MADRID = "28079"
BUDGET_SECONDS = 300
BUDGET_BYTES = 3 * 1024**3
SUBPROCESS_TIMEOUT = 2 * BUDGET_SECONDS

# Runs one model on Madrid with the pipeline's parameters; prints seconds, peak RSS (bytes) and node count.
SCRIPT = """
import json, resource, sys, time
from engine.config import Settings
from engine.model_pipeline import AGGREGATED, FINE_DEFAULT, _params, _read_nodes, boundary_of, latest_runs
from engine.model_pipeline import load_dasymetric_inputs
from engine.models.base import ModelInputs

model, cmun = sys.argv[1], sys.argv[2]
settings = Settings()
fine_run = latest_runs(cmun, settings=settings)[FINE_DEFAULT]
inputs = ModelInputs(cmun=cmun, fine_nodes=_read_nodes(fine_run, cmun, settings),
                     sections=load_dasymetric_inputs(cmun, settings).sections,
                     boundary=boundary_of(cmun, settings), fine_run_id=fine_run)
params_cls, model_cls = AGGREGATED[model]
start = time.perf_counter()
output = model_cls(_params(params_cls, cmun, None)).run(inputs)
seconds = time.perf_counter() - start
rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
peak = rss if sys.platform == "darwin" else rss * 1024  # bytes on macOS, KiB on Linux
print(json.dumps({"seconds": seconds, "peak_bytes": peak, "nodes": len(output.nodes)}))
"""


@pytest.mark.parametrize("model", ["kmeans", "schac2"])
def test_model_runs_on_madrid_within_the_budget(model: str, raw_dir) -> None:  # noqa: ARG001 - skips w/o data
    env = {**os.environ, "OMP_NUM_THREADS": "1"}
    done = subprocess.run(
        [sys.executable, "-c", SCRIPT, model, MADRID],
        capture_output=True,
        text=True,
        env=env,
        timeout=SUBPROCESS_TIMEOUT,
        check=True,
    )
    result = json.loads(done.stdout.strip().splitlines()[-1])

    assert result["nodes"] > 0
    assert result["seconds"] < BUDGET_SECONDS, result
    assert result["peak_bytes"] < BUDGET_BYTES, result
