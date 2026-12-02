# Onboarding Guide: Geospatial Indicator Engine (TFG)

> **Update 2026-12-02 — after phase 3, stage 2 (models and indicators).** The sections below
> "Snapshot of the codebase" describe the legacy code as found on 2026-12-01; it was deleted from the tree
> at the end of stage 2 (ADR-0001 exit criterion, recoverable with `git log -- legacy/`). The code is the
> package `src/engine`:
>
> | Need | Where |
> |---|---|
> | Stage 1 ETL | `uv run engine ingest --muni 28035 [--muni ...] \| --all`, then `uv run engine tables` |
> | Stage 2 models | `uv run engine model --muni 28035 [--model kmeans ...] [--fine dasymetric_landuse]` |
> | Stage 2 evaluations | `uv run engine evaluate --muni 28035 [--evaluation model_benchmark ...]`; `uv run engine runs` |
> | Canonical tables and contracts | `src/engine/schemas.py` (ADR-0002), data in `../data/silver/`, runs in `model_runs` (ADR-0007) |
> | Raw source adapters | `src/engine/sources/` (CAT, PARCELA, boundaries, census, facilities, hospital capacity) |
> | Population models | `src/engine/models/`: `dasymetric` (thesis land use + dwellings addition), `kmeans`, `schac2`, `centroids` |
> | Indicators | `src/engine/indicators/`: `two_step_fca` (2SFCA, E2SFCA, metres: ADR-0008), `proximity` |
> | Benchmarks | `src/engine/evaluation/`: `model_benchmark` (§4.3.5), `indicator_benchmark` (§3.7.2), `holdout` (addition) |
> | Pipelines, checks, manifest | `pipeline.py` (stage 1), `model_pipeline.py` (stage 2), `checks.py`, `manifest.py` (`../data/manifests/`) |
> | Model parameters | `configs/models/<name>.toml` (defaults + `[municipalities.<cmun>]` overrides) |
> | Source quirks / result changes | `docs/DATA.md` / `docs/CHANGELOG.md` |
> | Plans and decisions | `plans/stage1-etl.md`, `plans/stage2-models-indicators.md`, `docs/adr/` |
>
> Typical run for a municipality with hospitals nearby: `engine ingest` it and the municipalities its
> indicator benchmark needs (the error of `engine evaluate` lists them), `engine model --model
> dasymetric_landuse` for those neighbours, then `engine model` and `engine evaluate` for the target.
> End-to-end test of the six thesis municipalities: `ENGINE_E2E=1 uv run pytest tests/integration/test_stage2_end_to_end.py`.

> Snapshot of the codebase **as found on 2026-12-01**, before the restructuring.
> Source of truth for the methodology: `../Memoria final/Development of life quality indicators on Madrid.pdf` (June 2025).
> Older docs in `docs/` (Aug–Sep 2025) describe intended design and may not match the code.

## Overview
A Python engine that turns open geospatial data (Catastro CAT/SHP, INE census, IGN Nomecalles) for the
Community of Madrid into population models (dasymetric grid → K-means / SCHAC2 nodes) and a healthcare
accessibility indicator (standard and enhanced 2SFCA), plus a functional evaluation framework
(KDE/IDW surfaces → MAE, RMSE, SSIM) and matplotlib visualizations.

## Tech Stack
| Layer | Technology | Version |
|-------|-----------|---------|
| Language | Python | 3.12 (`.python-version`; thesis used 3.11, old env 3.9) |
| Env / deps | uv (`pyproject.toml` + `uv.lock`) | uv 0.13 |
| Geo | geopandas, shapely, pyproj, rasterio, rtree | 1.2 / 2.2 / 3.8 / 1.5 / 1.4 |
| Data / science | pandas, numpy, scipy, scikit-learn, scikit-image | 3.1 / 2.5 / 1.18 / 1.9 / 0.26 |
| Plots | matplotlib, seaborn | 3.11 / 0.13 |
| Tests / lint | pytest, ruff (declared, **not used yet**) | 9.2 / 0.17 |
| VCS / CI | **none** (no `.git`, no CI) | — |

`pyproject.toml` + `uv.lock` are the only manifest (stale `requirements*.txt` removed on 2026-12-01; see git history).

## Architecture
Three modules (thesis §3.4.1), communicating through **files on disk**, not through an API:

```
Raw-data/ (CAT, SHP, CSV)
   │  data_processing: ingestion → dasymetric (ParcelBasedDasymetricModel)
   ▼
results/results_<Muni>/dasymetric_nodes.csv      columns: node_id, population, nucleus_x, nucleus_y, terrain, ...
   │  data_processing: KMeansModel / SCHAC2Model (+ centroid models)
   ▼
results/results_<Muni>/{kmeans_clusters,schac2_population_nodes,cluster_centroids}.csv/.geojson
   │  indicator_engine: accessibility (2SFCA, enhanced 2SFCA) · evaluation (surfaces + metrics)
   ▼
results/{accessibility_results,evaluation_results,...}/*.json|csv
   │  visualization: orchestrators + visualizers (matplotlib PNG)
   ▼
results/**/visualizations/*.png
```

The de-facto data contract between modules is the **CSV column set** (`population`, `nucleus_x`,
`nucleus_y`, `terrain`) in EPSG:25830. The `Node` dataclass (`src/data_processing/models/node.py`) exists but
models mostly exchange DataFrames. Only the two centroid models subclass `ProcessingModelBase`;
Dasymetric, K-means, SCHAC and SCHAC2 each expose their own API (`run_complete_model`,
`run_complete_clustering`, `export_results`).

## Key Entry Points
- **Real entry points**: ~50 scripts at `Engine/` root, one per municipality × step
  (`generate_<muni>_{dasymetric,kmeans,schac2}.py`, `calculate_<muni>_accessibility.py`,
  `evaluate_*`, `generate_zona_sur_*`). Each does `sys.path.append('src')` and hardcodes its config.
- **`src/main.py`**: skeleton only (TODOs; indicator and visualization modules commented out). Not usable.
- **Batch**: `src/processed_data/run_batch_processing.py`, `monitor_batch.sh`.
- **Paths**: `src/shared/config/paths.py` (relative to CWD, legacy folder names).

## Directory Map
```
Engine/
  src/data_processing/   ingestion (CAT parser, SHP loaders), models/ (dasymetric, kmeans_clustering,
                         schac, schac2, geometric_centroid, population_weighted_centroid), validation, transformation
  src/indicator_engine/  accessibility/ (2SFCA + enhanced), evaluation/ (model benchmark),
                         indicator_evaluation/ (indicator benchmark), poi_services/, utils/ (KDE, interpolation)
  src/visualization/     core/ (base, styles), visualizers/ (single, grid, comparison), indicators/
  src/processed_data/    batch processing over all municipalities
  src/shared/            config/paths, land-use classifier, refcat normalizer, spatial matcher
  results/               all outputs (156 MB), folders named per municipality, inconsistent naming
  Raw-data -> ../data/raw  17 GB raw inputs (moved out of the repo on 2026-12-01; symlink keeps legacy
                         scripts working). Mostly duplicated in ../Raw-data-internet (33 GB incl. zips)
  docs/                  design docs from 2025 (partly aspirational)
  test_*.py              manual run scripts against real data, not pytest tests
  *.log                  run logs (up to 1 MB)
```

## Lifecycle of one analysis (Alcorcón, SCHAC2 accessibility)
1. `generate_alcorcon_dasymetric.py` → reads CAT (U+R) + `PARCELA.shp` → `dasymetric_nodes.csv` (~10 min).
2. `generate_alcorcon_schac2.py` → `SCHAC2Config(...)` hardcoded → `SCHAC2Model.run_complete_clustering`
   → `export_results` → `schac2_population_nodes.csv/geojson`.
3. `calculate_alcorcon_accessibility.py` → `AccessibilityOrchestrator` → 2SFCA scores.
4. `evaluate_alcorcon_models.py` → ground-truth surface (k-NN POI proximity + IDW) vs KDE surfaces → MAE/RMSE/SSIM.
5. `visualize_surfaces_3d.py` / `generate_*_visualizations.py` → PNGs.
Steps are chained manually; each script must be run from `Engine/` (CWD-relative paths).

## Conventions (detected)
- Files/modules `snake_case`, classes `PascalCase`; configs as `@dataclass` (`SCHAC2Config`, ...).
- Docstrings Google-style, type hints present but partial. Code and docs in **English**, discussion in Spanish
  (from `docs/memory_bank.md`).
- Errors: broad `except Exception` (216 occurrences), 4 bare `except:`; logging mixed with `print` (599).
- Imports via `sys.path` hacks (62); 15 absolute paths to the **old** location `/Users/.../Documents/TFG` (broken).
- Tests: none automated. Git: history unavailable (no repository).

## Known issues to resolve (see thesis §6)
- Carabaña MAE ≈ 718 on surfaces that should be normalized to [0,1] → normalization bug.
- Enhanced 2SFCA reports R² = 1.0 / Spearman = 1.0 → likely compared against itself.
- SSIM favours K-means (0.0395 vs 0.0149) while the thesis concludes SCHAC2 is superior; all SSIM ≈ 0.
- Duplicated packages: `evaluation` vs `indicator_evaluation`, two `data_validator.py`, three surface/interpolation modules.
- SCHAC (v1) kept although computationally infeasible.

## Common Tasks (today)
- **Env**: `cd Engine && uv sync`
- **Run a step**: `cd Engine && uv run python generate_carabana_schac2.py` (needs prior dasymetric output)
- **Tests / lint**: not set up (`uv run pytest` collects nothing meaningful)

## Where to Look
| I want to... | Look at... |
|--------------|-----------|
| Understand SCHAC2 | `src/data_processing/models/schac2/` + thesis §4.3.4 |
| Change dasymetric weights | `src/data_processing/models/dasymetric/class_weights.py`, `parcel_based_dasymetric.py` |
| Parse Catastro CAT files | `src/data_processing/ingestion/cat_parser_official.py`, `docs/CAT_Format_Specification.md` |
| 2SFCA / enhanced 2SFCA | `src/indicator_engine/accessibility/` + thesis §4.4 |
| Model benchmark (MAE/RMSE/SSIM) | `src/indicator_engine/evaluation/` + thesis §4.3.5 |
| Indicator benchmark (Spearman, Gini) | `src/indicator_engine/indicator_evaluation/` + thesis §3.7.2 |
| Maps / 3D surfaces | `src/visualization/`, `visualize_surfaces_3d.py` |
