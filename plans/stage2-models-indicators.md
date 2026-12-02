# Blueprint — Stage 2: population models and indicators (compacted 2026-12-02)

> Project: madrid-indicators (`Engine/`, GitHub `LucasMC2003/madrid-indicators`, branch `main`).
> Objective: thesis models and indicators on the stage 1 tables, both thesis evaluation frameworks reproduced
> faithfully with bugs fixed, plus labelled additions. Spec: thesis §2-§4, `docs/REFACTOR_SPEC.md`
> (#7, #13, #15, #16), `docs/CHANGELOG.md` (#1-#11), ADRs 0001-0008 (all accepted except 0003 proposed).
> Full history of this plan (inventory, adversarial review, sub-agent reports): `git log -- plans/stage2-models-indicators.md`.

## Status
| Step | State | Where |
|---|---|---|
| S0 contracts, run ids, model protocol, interfaces, shared fixtures | done | `schemas.py`, `runs.py`, `io.py`, `models/base.py`, `spatial.py`, `tests/conftest.py` |
| S1a dasymetric: thesis land use + dwellings addition | done | `models/dasymetric.py` |
| S1b census hold-out | done | `evaluation/holdout.py` (El Álamo WAPE: dwellings 0.145, land use 0.358) |
| S2 K-means (sub-agent) | done | `models/kmeans.py`, `_voronoi.py`, CHANGELOG #10 |
| S3 SCHAC2 (sub-agent) | done | `models/schac2.py`, `_schac2_*.py`, CHANGELOG #11 |
| S4 centroids (sub-agent) | done | `models/centroids.py` |
| S5 2SFCA / E2SFCA (sub-agent) | done | `indicators/two_step_fca.py` (= legacy at 1e-9) |
| S6 surfaces, metrics, proximity (sub-agent) | done | `evaluation/surfaces.py`, `metrics.py`, `indicators/proximity.py` |
| S7 indicator statistics (sub-agent) | done | `evaluation/indicator_stats.py` |
| S8a model benchmark | done | `evaluation/model_benchmark.py` |
| S8b indicator benchmark | done | `evaluation/indicator_benchmark.py` |
| S9 pipeline and CLI | done | `model_pipeline.py`, `cli.py` (`engine model/evaluate/runs`) |
| S10 end-to-end + review | done | `tests/integration/test_stage2_end_to_end.py`, review fixes 7a6dcf3, a10eeb2 |
| S11 retire legacy | done | `legacy/` deleted (results moved to `../legacy_results/`) |

Stage 2 complete. 372 tests pass, 1 opt-in e2e skipped (`OMP_NUM_THREADS=1 uv run pytest -q`); ruff clean; coverage 97 %.

## Available API (read the module docstrings before use)
- IO and runs: `io.write_table(df, spec, cmun=, run_id=)`, `read_table(spec, cmun=, run_id=)` (missing keys =
  wildcards), `append_table`; `runs.ModelRun.create(model, params, seed, inputs_manifest)`, `record_run`.
- Contracts (`schemas.get_spec`): stage 1 tables + `model_runs` (region, append), `population_nodes`,
  `node_regions`, `node_membership`, `allocation_report`, `accessibility` (all `run_cmun`), `evaluation_results` (`run`).
- Models (`models.base.PopulationModel.run(ModelInputs) -> ModelOutput`; params via
  `load_params(Params, cmun=)` from `configs/models/<model>.toml`; `finalize_nodes` checks conservation):
  `kmeans.KMeansModel/KMeansParams`, `schac2.SCHAC2Model/SCHAC2Params` (`merge_max_distance`, default =
  `max_search_distance`), `centroids.GeometricCentroidModel`, `WeightedCentroidModel`.
  Dasymetric has its own entry: `dasymetric.run_landuse / run_dwellings(DasymetricInputs, params) -> (nodes, report)`.
- Indicators: `two_step_fca.cost_matrix`, `two_step_fca`, `weighted_capacity`, `enhanced_two_step_fca`,
  `E2SFCAParams(d0_m=3600, beta_m=1800, k=3)`; `proximity.mean_knn_distance(points, {type: xy}, k=5)`.
- Evaluation: `surfaces.Grid/Surface/make_grid/idw/adaptive_kde/minmax/proximity_to_accessibility`,
  `metrics.mae/rmse/ssim` (masked), `indicator_stats.accuracy/ranking/discrimination`, `holdout.section_holdout`.

## Invariants
- TDD: RED test run and seen failing, then GREEN; Conventional Commits with the evidence in the body.
- `uv run ruff check .` and `OMP_NUM_THREADS=1 uv run pytest -q` before every commit (no pipes, or `set -o pipefail`).
- Every table written through `io` passes its contract; every run registered in `model_runs`; deterministic.
- Results that change thesis numbers get a CHANGELOG row. `expected_legacy*` fixtures are never edited.
- Source quirks → `docs/DATA.md`; decisions → ADR or this plan's log.

## Remaining steps (cold-start briefs)

### S8a — Model benchmark (thesis §4.3.5) — `evaluation/model_benchmark.py`
For one municipality and a set of model runs (fine = `dasymetric_landuse` for the thesis variant):
1. Ground truth (`label = thesis`): proximity on the fine nodes' nuclei with the **real** POIs from the
   `facilities` table (`kind` pharmacy and school; CHANGELOG #2, #3) → `idw` on `make_grid(boundary, 100)` →
   `proximity_to_accessibility`.
2. Each model surface: `adaptive_kde(nodes, regions, grid)` → `minmax`. Parcel-level models have no
   `node_regions`; pass `None`.
3. Metrics `mae`, `rmse`, `ssim` per model → `evaluation_results` rows (`evaluation = model_benchmark`).
4. Addition (`label = addition`): KDE(fine dasymetric) vs KDE(model), same metrics.
Tests: synthetic case with hand-checkable ordering (a model equal to the fine nodes scores SSIM 1 in the
addition); a `data` test on Carabaña with the real POIs. Budget: Alcobendas < 2 min.

### S8b — Indicator benchmark (thesis §3.7.2, fixes CHANGELOG #5/#13) — `evaluation/indicator_benchmark.py`
1. Demand rule (review C3): target municipality uses the evaluated model's nodes; every other municipality
   whose nodes lie within `d0_m` of a facility reachable from the target uses its dasymetric nodes; if a needed
   municipality has no dasymetric run, fail with the list. Record covered municipalities in the run params.
   Supply: all `facilities` with `kind = hospital` and capacity (89 hospitals, CNH 2025).
2. Compute 2SFCA and E2SFCA (`weighted_capacity` with ownership and CNH class) on the fine nodes (reference)
   and on each model's nodes; write `accessibility` rows.
3. Map model scores back to fine nodes via `node_membership` (parcel-level models: identity).
4. `indicator_stats.accuracy` and `ranking` on fine-node scores ("agreement with the fine-grained reference",
   not "accuracy" in prose), `ranking` also on population-weighted section means, `discrimination` per
   indicator → `evaluation_results` (`label = thesis`). Census hold-out (S1b) reported alongside (`addition`).
Tests: hand-computed 2-model synthetic case; demand-coverage failure; membership mapping; determinism.

### S9 — Pipeline and CLI
Assets with `run_id`: `dasymetric_landuse`, `dasymetric_dwellings` (+ `allocation_report`), `kmeans`,
`schac2`, `centroid`, `weighted_centroid` (fine = dasymetric_landuse by default, configurable), `accessibility`,
`evaluation_results`. `run_id` from `ModelRun.create(model, asdict(params), seed, inputs_manifest = latest stage 1
manifest id)`. CLI: `engine model --muni X [--model M ...]`, `engine evaluate --muni X [--evaluation ...]`,
`engine runs` (list `model_runs`). Manifest gains run ids and demand coverage. Tests with the miniature raw
tree of `tests/conftest.py` (`mini_settings`) extended with what the stage 2 assets need.

### S10 — End-to-end and review
Stage 1 + 2 for Carabaña 28035, El Álamo 28004, Alcorcón 28007, Alcobendas 28006, Fuenlabrada 28058,
Leganés 28074; integration tests (`data`, `slow`), determinism (two runs → identical frames); then an
`ecc:python-reviewer` sub-agent on all stage 2 code, fix CRITICAL/HIGH; update `docs/ONBOARDING.md`,
`REFACTOR_SPEC.md` (#7, #13, #15, #16 with a coverage report), CLAUDE.md; push. Recomputing and publishing
the thesis tables is the next phase, not this stage.

### S11 — Retire legacy
Delete `legacy/` and the tests that import it (legacy golden masters, `tests/unit/test_two_step_fca.py`,
`test_evaluation_surfaces.py`, `test_dasymetric_population.py` — their cases already live in the engine
tests); delete `tests/fixtures/access/make_legacy_fixture.py`; drop `pythonpath = ["legacy/src"]`; ADR-0001
exit criterion met.

## Open items (not blocking)
- SCHAC2 thesis divergences recorded in CHANGELOG notes: land-use constraint only in phase 1, density with an
  assumed 0.01 km² cell, inert parameters, square cells instead of parcel polygons — author decisions.
- Legacy Carabaña fixture has a duplicate zero-population `node_id` (`parcel_9866628VK7596N`).
- Rustic cartography or CAT-point fallback for *diseminados* is handled by the dwellings model (CAT points);
  the land-use model (thesis) ignores parcels without polygon.

## Decision log (summary)
- 2026-12-01 plan + adversarial review: run ids (C1), parcel node ids (C2), demand rule (C3), thesis land-use
  dasymetric kept next to the dwellings addition (H3), real POIs (H4), parallel sub-agents after S0 (H5/H6).
- 2026-12-02 ADRs 0005-0008 accepted; S0-S7 implemented (S2-S7 by six sub-agents in sibling worktrees, every
  diff reviewed before merge). Allocation balance per municipality; land use = V when a parcel has dwellings.
- 2026-12-02 SCHAC2 merge-distance filter kept as `merge_max_distance` (author decision).
- 2026-12-02 S8a: the fine run is also benchmarked against the ground truth (thesis label); the addition
  compares only the other models with the fine run. Ground truth uses the populated fine nuclei and all
  region POIs (a nucleus near the border may have its nearest pharmacy in the next municipality).
- 2026-12-02 S8b, demand rule made operational: a municipality is *needed* when its territory (boundary
  polygon) lies within `d0_m` of a hospital reachable from any target node of any evaluated run; only its
  nodes within `d0_m` of a reachable hospital enter the demand (no other node can change a target score).
  Runs without membership are scored at the fine node locations with their own provider ratios (equals
  identity when the nodes are the fine nodes; also covers dwellings vs land-use parcels). Section ranking
  is skipped below two sections (Carabaña has one). Census hold-out rows are `evaluation = census_holdout`.
- 2026-12-02 S9: stage 2 assets live in `engine/model_pipeline.py` (not `pipeline.py`, which stays the
  stage 1 ingest) to keep both modules small. Manifests gain `stage` (`ingest` / `models` / `evaluate`;
  stage 2 files end in `-models.json` / `-evaluate.json`); `run_id` inputs = latest complete *ingest*
  manifest that includes the municipality. A model `run_id` does not include `cmun` (same configuration
  and manifest → same id, partitioned by `cmun`); aggregated runs carry `fine_run_id` in their params,
  evaluation runs carry `cmun` (their table is partitioned by run only). Model configs are read from
  `configs/models/<params name>.toml` when present (landuse, e2sfca, benchmark: defaults). Evaluations
  use the latest fine run and the latest aggregated runs built on it; neighbours' demand uses the latest
  fine-model run of each municipality. One `accessibility` run per evaluated population run.
- 2026-12-02 S10: stage 1 + 2 on the six thesis municipalities (real silver): ingest 6.7 s (six) + 36 s
  (16 neighbours incl. Madrid); models 0.4-10.2 s per municipality (Leganés slowest), neighbours'
  land-use dasymetric ≤ 0.5 s each, evaluations 0.6-2.9 s. Isolated e2e test: 85 s. Alcobendas exposed a
  CAT year typo (0187, fixed in 08dee33, DATA.md). Review findings fixed: HIGH silhouette (CHANGELOG #12),
  MEDIUM NaN weights in `apportion`, `fine` validation in `run_evaluations`, lazy neighbour `in`,
  manifest write masking errors. Not fixed (MEDIUM/LOW, recorded for the next phase): land-use
  allocation report puts the unallocated remainder in the first section; partial `weights` overrides
  replace the whole land-use table; `adaptive_kde` silently falls back to circular kernels when region
  ids do not match; `run_id` hashes a static `__version__`, so code changes reuse run ids; clearer
  errors for empty grid masks; duplicated `NODE_COLUMNS`; dead `ModelInputs.parcels`.
- 2026-12-02 S11: `legacy/` deleted with the five legacy-importing test files and the npz generator;
  `pythonpath` and ruff `extend-exclude` dropped. The seven git-ignored legacy result folders (50 MB,
  not in git history) were moved, not deleted, to `../legacy_results/` with their relative paths.
  Engine `apportion` cases were ported to `tests/unit/models/test_apportion.py` first (the legacy test
  was its only coverage).
- 2026-12-02 — Author decision: K-means keeps silhouette k-selection (k = 2 in Carabaña, Alcorcón and
  Alcobendas with stage 1 data, vs k = 7 in the thesis); matching the thesis numbers is not a goal. The
  territory-based demand rule (S8b) is accepted.
