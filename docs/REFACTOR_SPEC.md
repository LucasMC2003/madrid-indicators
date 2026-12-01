# Refactor Specification (TDD)

> Companion to `docs/ONBOARDING.md` (current state). This file states **what we want**, as user journeys and
> testable guarantees, following the ECC `tdd-workflow`. Started 2026-12-01.
> Test runner: **pytest via uv** (`uv run pytest`), coverage with `pytest-cov`, lint with `ruff`.

## Goal
Keep the thesis methodology (three modules, Municipality → Node data model, dasymetric → K-means / SCHAC2 →
2SFCA → evaluation → visualization) and turn the code into an installable, configurable, tested package
that runs any municipality with one command and reproduces (or knowingly corrects) the thesis results.

## Ground rules
1. **Characterize before changing.** Every behaviour we refactor is first pinned by a golden-master test
   against today's outputs. A refactor commit must leave those tests green.
2. **Fix bugs explicitly.** A suspected bug (see "Known issues") gets its own RED test that encodes the
   *correct* behaviour, then a fix commit. The golden master is updated in that same commit, with the reason.
3. **No silent result changes.** Any change to numbers reported in the thesis is listed in `docs/CHANGELOG.md`.
4. Code and docs in English; discussion in Spanish.

## Target structure (end of phase 3)
```
Engine/                      ← git repository root
  pyproject.toml             single manifest (uv), entry point `engine = "engine.cli:app"`
  src/engine/
    config.py                typed settings (paths from env/TOML, per-model configs)
    io/                      CAT parser, SHP/CSV loaders, exporters
    models/                  base.py (one interface), dasymetric/, kmeans/, schac2/, centroids/
    indicators/              two_step_fca.py (standard + enhanced), proximity.py
    evaluation/              surfaces.py, metrics.py, framework.py  (single package)
    viz/                     maps, surfaces, comparisons
    cli.py                   `engine run --muni 28035 --model schac2`, `engine evaluate ...`
  configs/                   per-municipality / per-model TOML (replaces ~50 scripts)
  tests/unit/  tests/integration/  tests/fixtures/
  archive/                   legacy scripts kept for reference until deleted
../data/raw/                 raw inputs, outside the repository (path set by ENGINE_DATA_DIR)
```

## User journeys
- **J1 — Reproduce.** As the author, I want to rerun the Carabaña pipeline and get the same nodes and
  metrics as the thesis, so that I can refactor without fear.
- **J2 — One command per municipality.** As an analyst, I want `engine run --muni <INE code> --model schac2`
  instead of a script per municipality, so that adding Getafe needs a config line, not a new file.
- **J3 — Interchangeable models.** As a researcher, I want every population model to implement one interface
  and return the same Node schema, so that indicators and evaluation work with any model (thesis §4.2).
- **J4 — Trustworthy benchmark.** As a reader of the thesis, I want MAE/RMSE/SSIM computed on correctly
  normalized, aligned surfaces, so that the model comparison is valid.
- **J5 — Correct indicator.** As a planner, I want the standard and enhanced 2SFCA to follow the formulas of
  §2.1.3 and §4.4 exactly, so that accessibility scores can be trusted.
- **J6 — Portable setup.** As a new contributor, I want `uv sync && uv run pytest` to work on a clean
  checkout without absolute paths, so that the project is reproducible (thesis non-functional requirement).

## Test specification
Status: `TODO` = not written · `RED` = written and failing for the intended reason · `PASS`.

| # | Guarantee | Journey | Type | Phase | Status |
|---|-----------|---------|------|-------|--------|
| 1 | K-means on the stored Carabaña dasymetric nodes reproduces the stored clusters (labels/centroids, `random_state=42`) | J1 | golden master | 1 | PASS |
| 2 | SCHAC2 on the stored Carabaña dasymetric nodes reproduces the stored 5 nodes (population, centroid ±1 m) | J1 | golden master | 1 | PASS |
| 3 | Population is conserved by K-means and SCHAC2 (sum in = sum out) | J3 | unit | 1 | PASS |
| 4 | Package imports without `sys.path` manipulation (`import engine`) | J6 | unit | 3 | PASS |
| 5 | No absolute paths in `src/` (static check) | J6 | unit | 3 | PASS |
| 6 | Config loads from TOML/env; missing data dir fails with a clear error | J2, J6 | unit | 3 | PASS |
| 7 | Every population model implements the base interface and outputs the Node schema (`node_id, model, nucleus, polygon, land_use, area, population`) | J3 | contract | 4 | TODO |
| 8 | Min-max normalization maps any non-constant surface to [0,1]; constant surface handled without NaN | J4 | unit | 2 | PASS |
| 9 | MAE and RMSE between two normalized surfaces are ≤ 1 (Carabaña regression: was 718) | J4 | unit + regression | 2 | PASS |
| 10 | SSIM of a surface with itself is 1; with its inverse is low | J4 | unit | 2 | PASS |
| 11 | Standard 2SFCA matches a hand-computed 3-supply × 4-demand example | J5 | unit | 2 | PASS |
| 12 | Enhanced 2SFCA with β→∞, k=all and unit capacities reduces to standard 2SFCA | J5 | unit | 2 | PASS |
| 13 | Indicator evaluation compares a node-based indicator against the dasymetric one, never against itself (R²=1 regression) | J4, J5 | regression | 2 | RED (diagnosed) |
| 14 | Dasymetric model distributes the full census population of the municipality (Carabaña: 1615 of 2169 today) | J1 | regression | 2 | PASS |
| 15 | `engine run --muni 28035 --model schac2` produces the same output as test 2 | J2 | integration | 3 | TODO |
| 16 | Coverage of `src/engine` ≥ 80 % | all | coverage | 5 | TODO |

## Known issues (each becomes a RED test before any fix)
| Issue | Evidence | Test |
|-------|----------|------|
| Carabaña MAE ≈ 718 on "normalized" surfaces | thesis Table 6.1 | 9 |
| Enhanced 2SFCA R² = 1.0, Spearman = 1.0 | thesis Table 6.2 | 13 |
| SSIM ≈ 0.01–0.04 for both models, contradicts conclusion | thesis Table 6.1 | 10 |
| Dasymetric output loses ~25 % of Carabaña's population (1615 vs 2169 expected) | `results_Carabaña/carabana_schac2_summary.json` | 14 |

## Phases
1. **Safety net** — git, `.gitignore`, data outside the code, golden masters (tests 1–3).
2. **Verify results** — tests 8–14; fix or document each known issue.
3. **New structure** — `src/engine` package, config, CLI, logging; archive root scripts (tests 4–6, 15).
4. **Consolidate duplicates** — one evaluation package, one model interface (test 7); archive SCHAC v1.
5. **Tests and CI** — fill coverage to 80 %, ruff, GitHub Actions (test 16).
6. **Optional** — dasymetric performance (all 179 municipalities), API / web UI.

## Evidence log
### Phase 1 — golden masters (2026-12-01)
- Characterization tests, so there is no RED stage: they pin existing behaviour and passed on first run.
- Reproducibility check: K-means and SCHAC2 rerun on Python 3.12 / pandas 3.1 / scikit-learn 1.9 match the
  September 2025 outputs (Python 3.9 / pandas 2.3) to a max abs diff of 1e-9 (byte-level CSV differences are float formatting only).
- Command: `uv run pytest -q` → `5 passed in 2.56s`.
- Sensitivity: rerunning K-means with `k=4, random_state=7` makes the centroid comparison fail (mutation detected).
- Fixtures: `tests/fixtures/carabana/` (dasymetric input + expected K-means centroids/assignments + SCHAC2 nodes, ~550 KB).

### Phase 2 — verification (2026-12-01)
- #8-#10 `tests/unit/test_evaluation_surfaces.py`: RED ImportError (`proximity_to_accessibility` missing) → GREEN 8 passed (06240e3).
- #11-#12 `tests/unit/test_two_step_fca.py`: standard 2SFCA passed the hand-computed case on first run; RED 3 failed
  (missing `ownership_type`, loader dropping type/ownership, `argpartition` kth out of bounds) → GREEN (0898241).
- #14 `tests/unit/test_dasymetric_population.py`: RED `assert 1292 == 2169` → GREEN, 25 passed in total (8c3a100).
- #13 not fixed: the indicator benchmark needs the 2SFCA computed on dasymetric nodes; see `docs/CHANGELOG.md` #5.
- Findings and affected thesis results: `docs/CHANGELOG.md`.

### Phase 3, stage 1 — ETL (2026-12-01)
- Plan: `plans/stage1-etl.md` (blueprint, adversarial review applied). ADRs 0001-0004 in `docs/adr/`.
- #4 `tests/unit/test_config.py::test_engine_imports_from_any_directory_without_pythonpath`, #5 static check
  for absolute paths / `sys.path` in `src/engine`, #6 settings from `ENGINE_DATA_DIR` with actionable error.
- New package `src/engine`: 10 canonical tables with pandera contracts, adapters for CAT (from the official
  spec), PARCELA, boundaries, Censo/padrón and facilities, asset pipeline, manifest, CLI.
- End-to-end: `uv run engine ingest --muni 28035 --muni 28004` → 15 tables in ~2 s;
  `tests/integration/test_ingest.py` (8 tests, marker `data`).
- #7 (common model interface) and #15 (`engine run ... --model schac2`) move to stage 2.
