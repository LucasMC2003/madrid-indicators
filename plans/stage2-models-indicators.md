# Blueprint — Stage 2: population models and indicators on the canonical tables

> Project: madrid-indicators (`Engine/`, repo `LucasMC2003/madrid-indicators`, branch `main`).
> Objective: port the thesis models (land-use dasymetric, K-means, SCHAC2, centroids) and indicators
> (2SFCA, enhanced 2SFCA, proximity) from `legacy/` into `src/engine` on the stage 1 tables, re-implement
> both thesis evaluation frameworks (§4.3.5 model benchmark, §3.7.2 indicator benchmark) faithfully with
> their bugs fixed, and add — clearly labelled — a dwellings dasymetric and a census hold-out validation.
> Spec: thesis §2-§4, `docs/REFACTOR_SPEC.md` (#7, #13, #15, #16), `docs/CHANGELOG.md` (#1-#9).
> Inputs: legacy inventory (code-explorer sub-agent) and adversarial review (architect sub-agent),
> both 2026-12-01. Strategy: strangler fig (ADR-0001). Created 2026-12-01, revised the same day.

## Invariants (checked after every step)
- `uv run pytest -q` and `uv run ruff check .` green (no pipes, or `set -o pipefail`).
- Every table passes its contract; every model run is deterministic (explicit seed, stable sorts,
  `OMP_NUM_THREADS=1` in tests) and keyed by a `run_id` (ADR-0007).
- Only S0 changes `schemas.py`, `pyproject.toml`, `uv.lock`, `tests/conftest.py`; only S9 changes `pipeline.py`.
- A legacy behaviour is pinned by a golden master **before** it is ported. Fixes that change numbers are
  separate commits with a RED test, a new versioned expected file (legacy expectations stay frozen) and a
  CHANGELOG row with the delta summary.

## Legacy facts (inventory)
- Dasymetric used by the thesis: `parcel_based_dasymetric.py` — land-use weight table × parcel area over a
  4-strategy cascade (fuzzy refcat matching, spatial matching, invented land use from area, uniform).
  Raster dasymetric files are unused. `apportion()` already fixed the truncation (CHANGELOG #8).
- K-means ≈400 core lines; bugs: anisotropic `StandardScaler`, unweighted WCSS, empty cluster → (0,0),
  stale convergence check, global `np.random.seed`. Elbow and silhouette k-selection (thesis §4.2 keeps both).
- SCHAC2 ≈450 core lines; bugs: O(n²) contiguity graph with dangling ids, unused R-tree, O(n³) distance
  rebuilds, density /km² swamping the 0.7·P + 0.3·density score; deterministic despite unused seed.
- Centroids: hand-written shoelace; replace by `shapely` + weighted mean (both are thesis models §2.1).
- 2SFCA/E2SFCA: python loops, ownership keys `Público (SERMAS)`/`Privado`, seconds vs metres mislabel.
- Surfaces: IDW ×3, ground truth re-interpolated onto itself, SSIM with NaN edges, KDE scale mismatch.
- Indicator statistics fine; heuristic overall score; synthetic ground truth (CHANGELOG #5).

## Contracts (S0) — ADR-0007
| Table | Partition | Key | Columns |
|---|---|---|---|
| `model_runs` | region (append) | `run_id` | `model`, `params_json`, `seed`, `code_version`, `inputs_manifest`, `created` |
| `population_nodes` | `run_id`/`cmun` | `run_id`, `node_id` | `cmun`, `section_id` (dominant section), `land_use`, `population` (int ≥ 0), `area_m2`, `geometry` (Point, thesis *nucleus*) |
| `node_regions` | `run_id`/`cmun` | `run_id`, `node_id` | `geometry` (Polygon). Not written for parcel-level models: their region is `parcels` by `node_id = refcat` |
| `node_membership` | `run_id`/`cmun` | `run_id`, `fine_node_id` | `node_id`, `fine_run_id` (dasymetric run it aggregates) |
| `allocation_report` | `run_id`/`cmun` | `run_id`, `section_id` | `census_population`, `allocated`, `unallocated`, `method` (dwellings / built area / parcel area / cat_point / no_geometry) |
| `accessibility` | `run_id`/`cmun` | `run_id`, `node_id` | `indicator`, `score`; run params (d0_m, beta_m, k, weights, `demand_run_ids`) live in `model_runs` |
| `evaluation_results` | `run_id` (one file per evaluation run) | `run_id`, `evaluation`, `cmun`, `model_run_id`, `metric` | `value`, `label` (`thesis` / `addition`) |

Node ids: parcel-level models use `node_id = refcat` (population summed over the sections a parcel
overlaps; `section_id` = section with the largest share). Aggregated models use `<model>-<n>`.
`run_id` = short hash of (model, params, seed, code version, input manifest hash).

## Steps

### S0 — Foundations for parallel work (serial, lead, strongest model)
1. `io`: multi-key hive partitions (`run_id=…/cmun=…`), append-only region table for `model_runs`.
2. `schemas.py`: the seven contracts above. `engine/runs.py`: `run_id` hashing, `model_runs` writer.
3. `engine/models/base.py`: `ModelInputs` (dasymetric nodes frame, parcels, sections, boundary),
   `ModelOutput` (nodes, regions | None, membership | None), `PopulationModel` protocol, params as frozen
   dataclasses loaded from `configs/models.toml` (`tomllib`, schema + loader + tests).
4. `engine/spatial.py`: cKDTree k-nearest and within-radius, weighted centroid, representative point.
   `engine/evaluation/surfaces.py` **signatures only** (`Grid`, `Surface`, function stubs raising
   `NotImplementedError`) so S6 and S8 agree. `engine/indicators/two_step_fca.py` signatures likewise.
5. Tests layout: `tests/unit/models/`, `tests/unit/indicators/`, `tests/unit/evaluation/` with
   `__init__.py`; pytest `--import-mode=importlib`; markers `data`, `slow`.
6. Split `test_golden_master_carabana.py` into `test_golden_master_kmeans.py` and `..._schac2.py`, and
   fixtures into `tests/fixtures/carabana/{kmeans,schac2}/` with `expected_legacy.*` (frozen);
   `tests/conftest.py`: `legacy_dasymetric_inputs()` adapter (legacy CSV → `ModelInputs`), tiny synthetic
   inputs, a masked grid fixture.
7. ADRs 0005-0008. Verify: `uv run pytest -q`; exit: all signatures importable, contracts tested, plan
   briefs for S2-S7 written in this file.

### S1a — Dasymetric models (serial, lead, strongest model) — depends S0
- `dasymetric_landuse` (**thesis method**, ADR-0005): land-use weight table × parcel area per municipality,
  using correct refcat joins from stage 1 (the fuzzy/invented-land-use cascade is dropped and recorded as a
  bug fix in CHANGELOG), `apportion` exact to the Censo municipal total.
- `dasymetric_dwellings` (**addition**, ADR-0005): section population → parcels by `dwellings × share`;
  fallbacks in order: residential built area, parcel area, CAT point (diseminados); the 41 sections
  without 2024 geometry are allocated to CAT points inside the municipality when possible, otherwise
  counted as `unallocated`. Section totals exact by construction (contract test, never a metric).
- `allocation_report` for both. Tests: hand-computed 2-section case, conservation (allocated +
  unallocated = census), each fallback, El Álamo integration (`data`).

### S1b — Census hold-out (serial, lead) — depends S1a
Predict each section of multi-section municipalities from the municipal total × the section's share of
the model's proxy (dwellings; land-use weighted area; plain area and residential built area as
baselines). Report WAPE and population-weighted MAE per municipality, stratified by second-home
share (dwellings / residents); INE ±3 perturbation stated as noise floor. Label `addition`.

### S2 — K-means port (parallel, sub-agent, worktree `../wt-kmeans`, branch `stage2/kmeans`) — depends S0
`src/engine/models/kmeans.py` (+ `_voronoi.py`): Lloyd with population-weighted centroids, k-means++ and
weighted init, k selection (elbow, silhouette), Voronoi regions clipped to the boundary. Commit 1: as is,
passing `test_golden_master_kmeans.py` against `expected_legacy.*`. Then one commit per fix (isotropic
metric, weighted WCSS, empty cluster keeps previous centroid, convergence on current update, local
`np.random.Generator`), each with RED test + `expected_v<n>_<fix>.*` + delta summary (centroid shift,
population moved, ARI). Verify: `uv run pytest tests/unit/models/test_kmeans*.py tests/integration/test_golden_master_kmeans.py -q`;
coverage of the module ≥ 80 %; determinism test.

### S3 — SCHAC2 port (parallel, sub-agent, strongest model, worktree `../wt-schac2`) — depends S0
`src/engine/models/schac2.py`: population-guided pre-clustering and heuristic merge loop. Commit 1 as is
against `expected_legacy.*`. Fixes, one commit each: `shapely.STRtree` contiguity on node regions with
consistent ids, density normalized to [0, 1] (thesis formula), incremental distance updates, drop the
unused R-tree module. Properties: population conserved, clusters contiguous, single land use per cluster
when constrained. Performance budget: El Álamo < 30 s, Alcobendas < 5 min (`slow`); Madrid out of scope
(documented). Verify like S2.

### S4 — Centroid models (parallel, sub-agent, worktree `../wt-centroids`) — depends S0
`src/engine/models/centroids.py`: geometric centroid per census section (population = section population)
and population-weighted centroid of the fine nodes per section (thesis §2.1.1-2.1.2). Hand-computed tests.

### S5 — Accessibility (parallel, sub-agent, worktree `../wt-access`) — depends S0
`src/engine/indicators/two_step_fca.py` (signatures from S0): vectorized 2SFCA and enhanced 2SFCA
(Gaussian decay, k-nearest, S*_j = f_t · Σ w_m c_jm with `public/private/mutual` and CNH classes),
parameters `d0_m=3600`, `beta_m=1800`, `k=3` (legacy values, ADR-0008). Port the hand-computed tests;
store the legacy loop outputs on a random 50 × 10 case as a fixture (legacy will be deleted in S11).

### S6 — Surfaces and metrics (parallel, sub-agent, worktree `../wt-surfaces`) — depends S0
Implement S0's `surfaces.py` (IDW with cKDTree, exact at data points; adaptive elliptical KDE with SDE per
node region, population-weighted, one scale; min-max and `proximity_to_accessibility`), `metrics.py`
(MAE, RMSE, SSIM computed only inside the mask), `indicators/proximity.py` (mean distance to the k nearest
POIs per type, averaged across types). Port `test_evaluation_surfaces.py`; hand-computed IDW/kNN cases.
Budget: KDE for Alcobendas on 100 m grid < 60 s.

### S7 — Indicator statistics (parallel, sub-agent, worktree `../wt-stats`) — depends S0
`src/engine/evaluation/indicator_stats.py`: MAE, RMSE, R², Spearman, Kendall, vectorized pairwise
agreement, top-quartile overlap, CV, Gini (non-negative). No heuristic overall score. Hand-computed tests
and properties.

### S8a — Model benchmark (serial, lead) — depends S1a, S2-S4, S6
Thesis §4.3.5 faithful and fixed: ground truth from the **real** pharmacies and schools (CHANGELOG #2, #3)
on `dasymetric_landuse` nodes → IDW → normalize → invert; model surfaces = adaptive KDE; same masked grid;
MAE, RMSE, masked SSIM (`label = thesis`). Addition: KDE(dasymetric) vs KDE(model) (`label = addition`).

### S8b — Indicator benchmark (serial, lead) — depends S1a, S5, S7, S8a
Thesis §3.7.2 with #13 fixed: both 2SFCA variants on the fine dasymetric nodes (reference) and on each
model's nodes, mapped back through `node_membership`; "agreement with the fine-grained reference",
ranking stability on population-weighted section means, discriminatory power.
Accessibility demand rule (fixes C3): the target municipality uses the evaluated model; every other
municipality within `d0_m` + k-nearest reach uses dasymetric; missing coverage fails the run; coverage
and the Community-border edge (no Toledo/Guadalajara facilities) go to the manifest.

### S9 — Pipeline and CLI (serial, lead) — depends S8b
Stage 2 assets with `run_id`; `engine model --muni X --model M [--config configs/models.toml]`,
`engine evaluate --muni X`; manifest gains run ids and coverage.

### S10 — End-to-end + review (serial, lead) — depends S9
Carabaña, El Álamo, Alcorcón, Alcobendas, Fuenlabrada, Leganés; integration tests (`data`, `slow`);
determinism (two runs → identical frames); `ecc:python-reviewer` on stage 2; docs; push. Recomputing the
thesis tables is the next phase.

### S11 — Retire legacy (serial, lead) — depends S10. Delete `legacy/` once nothing imports it.

## Dependency graph
```
S0 ─┬─> S1a ─> S1b ───────────────────────┐
    ├─> S2 ─┐                             │
    ├─> S3 ─┤                             │
    ├─> S4 ─┼─ lead merges ─> S8a ─> S8b ─┴─> S9 ─> S10 ─> S11
    ├─> S5 ─┤                (S8b also needs S5, S7)
    ├─> S6 ─┤
    └─> S7 ─┘
```

## Execution decision (agents)
- **Lead (this session):** S0, S1a/b, merges, S8-S11 — modelling and integration decisions need the
  stage 1 and data context.
- **Six sub-agents in parallel for S2-S7**, each in a git worktree that is a **sibling of `Engine/`**
  (`TFG/wt-<step>`, so `../data` resolves; `ENGINE_DATA_DIR` also exported), on branch `stage2/<step>`,
  with `uv sync --frozen`. They must not touch `schemas.py`, `pipeline.py`, `pyproject.toml`, `uv.lock`,
  `tests/conftest.py` or other steps' files; they commit on their branch only (no push) and report
  RED/GREEN evidence and coverage. S3 uses the strongest model.
- **Why now and not in stage 1:** after S0 the six ports touch disjoint files and have fixed oracles; this
  also keeps ~2,000 lines of porting out of the lead's context.
- **Review gates:** this plan (architect, done); lead reviews each branch diff and every fixture change
  before merging; `ecc:python-reviewer` on all of stage 2 in S10.

## Sub-agent brief (common to S2-S7, written in S0)
- Work only in your worktree `/Users/<user>/Proyectos/TFG/wt-<step>` on branch `stage2/<step>`. Never
  touch the main checkout `Engine/`, never push, never merge.
- Read first: `CLAUDE.md`, this plan (your step + "Legacy facts" + "Contracts"), `src/engine/models/base.py`,
  `src/engine/spatial.py`, the stub you implement (if any), `tests/conftest.py`, and the legacy files listed
  in your step. ADRs 0005-0008 are accepted.
- Allowed files: your step's modules under `src/engine/…`, their tests under `tests/unit/<area>/` and
  `tests/integration/` (only the files named in your step), your own `configs/models/<model>.toml`, and new
  fixtures under `tests/fixtures/<your-step>/` or versioned `expected_v<n>_<fix>.*` next to the frozen
  `expected_legacy.*`. Forbidden: `schemas.py`, `pipeline.py`, `io.py`, `models/base.py`, `spatial.py`,
  `pyproject.toml`, `uv.lock`, `tests/conftest.py`, `legacy/`, other steps' files, `expected_legacy.*`.
  If you need a shared change, stop and report it instead.
- TDD: write the test, run it and see it fail for the intended reason (RED), implement (GREEN), commit.
  Commit messages: Conventional Commits with the RED and GREEN evidence in the body. One fix per commit.
- Verify before every commit: `OMP_NUM_THREADS=1 uv run pytest -q` and `uv run ruff check .` (no pipes, or
  `set -o pipefail`), then `uv run ruff format <your files>`. Coverage of your module ≥ 80 %
  (`uv run pytest --cov=engine.<module> --cov-report=term-missing <your tests>`). Add a determinism test.
- Style: functions < 50 lines, type hints, Google docstrings, `logging` not `print`, no globals/global RNG
  (`np.random.default_rng(seed)`), English in code. Python 3.12, pandas 3 (str dtype, copy-on-write).
- Final report (< 400 words): commits (hash + subject), RED/GREEN evidence per commit, coverage, numbers
  that changed vs `expected_legacy` with the delta summary, deviations from the plan, open questions.

## Out of scope
Recomputing/publishing thesis tables (next phase); r5py travel times; stage 3 web (note: publish at
section or 100 m grid level for statistical confidentiality; check Catastro/INE/CNH licences before any
commercial use); Dagster; `n_services` as a capacity metric (deferred).

## Plan mutation log
- 2026-12-01 — adversarial review (architect, strongest model). Applied: C1 `model_runs` + `run_id` keys
  and partitions; C2 parcel node ids and no region copies; C3 deterministic demand rule and coverage;
  H1 hold-out with baselines, WAPE, multi-section only, stratification; H2 `allocation_report` and
  unallocated population; H3 thesis land-use dasymetric ported alongside the dwellings addition; H4 real
  POIs + labelled addition; H5 S0 deliverables for parallel work; H6 sibling worktrees, frozen lock;
  M1 frozen legacy expectations and delta summaries; M2 budgets, `slow`, determinism; M3 S1/S8 split, TOML
  in S0; M4 `d0_m`/`beta_m`. Kept elbow/silhouette and weighted centroid (both in the thesis). Rejected:
  "Engine is not a git repository" (it is; the reviewer looked at its parent folder).
- 2026-12-02 — S0 done (contracts, protocol, interfaces, split golden masters). A unit test depended on the
  `Raw-data` symlink and failed in worktrees; fixed before launching sub-agents.
- 2026-12-02 — S1a deviations: (1) the 41 sections without 2024 geometry are reported `no_geometry` and stay
  unallocated (assigning CAT points to a section without geometry is not determinable); (2) the
  `allocation_report` balance is checked per run and municipality, because the thesis land-use method only
  matches the municipal total; (3) land use of a parcel = `V` if it has any dwelling, else dominant use
  (otherwise mixed buildings with garages get weight 0); (4) dasymetric totals use the sum of sections
  (Carabaña 2,166), not the municipal row (2,169) — INE perturbation, see DATA.md.
- 2026-12-02 — S4, S5, S6, S7 merged (sub-agents, lead review of every diff; no forbidden files touched).
  Decisions recorded by the agents: centroid of the section clipped to the boundary; hospital class bonus
  matched exactly against CNH class names; masked SSIM averages only windows fully inside the mask; KDE
  kernels are 1σ SDE ellipses floored at `min_bandwidth_m`; indicator ratios are fractions (0-1), r² is NaN
  for a constant reference, range ratio = p90/p10. `tests/fixtures/access/make_legacy_fixture.py` imports
  legacy and must be removed or frozen in S11.
- 2026-12-02 — S2 (K-means) and S3 (SCHAC2) merged after lead review. K-means: legacy reproduced exactly, 5
  fixes (CHANGELOG #10). SCHAC2: legacy reproduced exactly; the "unused R-tree" of the inventory was in fact a
  300 m centroid filter on merges — removed in fix (d) and flagged as an author decision (CHANGELOG #11),
  together with three thesis divergences (land-use constraint in merges, density units, contiguity shape).
