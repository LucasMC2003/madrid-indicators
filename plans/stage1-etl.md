# Blueprint — Stage 1: ETL of population and geographic data

> Project: madrid-indicators (`Engine/`, repo `LucasMC2003/madrid-indicators`, branch `main`).
> Objective: replace the legacy ingestion with a data-engineering pipeline that turns raw open data
> into **validated canonical tables (GeoParquet)** for any municipality of the Community of Madrid.
> Strategy: strangler fig (ADR-0001). Spec: thesis §3.2 (CRISP-DM data understanding/preparation)
> and §4.2 (common Node schema). Mode: direct commits on `main` (solo project, CI arrives in phase 5).
> Created 2026-12-01. Stage 2 (models/indicators) and stage 3 (web) get their own blueprints.

## Invariants (checked after every step)
- `uv run pytest -q` is green, including the Carabaña golden masters.
- `uv run ruff check src/engine tests` is clean.
- No absolute paths and no `sys.path` manipulation in `src/engine`.
- Raw data is read-only; nothing under `data/raw` is modified.
- Every gold table passes its contract before it is written.

## Target layout
```
Engine/
  src/engine/
    __init__.py
    config.py                 Settings (pydantic-settings): data_dir, layer paths
    schemas.py                pandera contracts of the canonical tables
    io.py                     GeoParquet read/write with contract validation + manifest
    sources/                  one adapter per raw source (pure functions: path -> DataFrame)
      cadastre_cat.py         CAT fixed-width (records 11 and 15) per official spec
      cadastre_shp.py         PARCELA (and CONSTRU) from per-municipality ZIPs
      boundaries.py           muni2024 / dist2024 / secc2024
      census.py               Censo 2021 by census section; INE padrón by municipality
      facilities.py           hospitals (+ curated capacity), health centres, pharmacies, schools
    pipeline.py               asset-shaped build functions + registry, per municipality
    cli.py                    `engine ingest --muni 28035` / `--all`, `engine tables`
  reference/hospitales_capacidad.csv   curated by the author, versioned
  tests/unit/sources/*        adapter tests on tiny real excerpts (tests/fixtures/raw/)
  tests/integration/test_ingest_carabana.py   end-to-end on real data (skipped without data)
  legacy/                     old code + root scripts, frozen (ADR-0001)
../data/
  raw/        immutable downloads (= bronze)
  silver/     <table>/cmun=<INE>.parquet  standardized, validated
  manifests/  <run-id>.json  sources (sha256), row counts, contract results
```

## Canonical tables (gold contract, all geometry EPSG:25830)
| Table | Grain | Key columns |
|---|---|---|
| `municipalities` | municipality | `cmun` (5-digit INE), `name`, `geometry` |
| `census_sections` | section | `section_id` (10-digit INE), `cmun`, `district_id`, `geometry` |
| `section_population` | section, year | `section_id`, `year`, `population` (Censo 2021) |
| `municipal_population` | municipality, year | `cmun`, `year`, `population` (INE padrón) |
| `parcels` | cadastral parcel | `refcat` (14 chars), `cmun`, `area_m2`, `geometry` |
| `cadastral_parcels` | parcel (CAT rec. 11) | `refcat`, `cmun`, `land_area_m2`, `built_area_m2`, `x`, `y` |
| `cadastral_units` | property (CAT rec. 15) | `refcat`, `unit_seq`, `use_code`, `built_area_m2`, `year_built` |
| `parcel_attributes` | parcel | `refcat`, `dwellings`, `residential_area_m2`, `dominant_use` (derived from rec. 15) |
| `facilities` | facility | `facility_id`, `kind` (hospital, health_centre, pharmacy, school), `cmun`, `name`, `capacity`, `ownership`, `subtype`, `geometry` |

`population_nodes` (thesis Node, §4.2) is a **stage 2 output** and is only declared here as a contract.

## Steps

### S0 — Freeze legacy code (serial, default model)
Context: legacy packages live in `src/{data_processing,indicator_engine,visualization,shared,processed_data}`
and ~50 scripts at the root; golden masters import them via `pythonpath = ["src"]`.
Tasks: `git mv` legacy packages to `legacy/src/`, root scripts/CSV/shell to `legacy/scripts/`;
set pytest `pythonpath = ["src", "legacy/src"]`. Legacy scripts become reference only (not runnable in place).
Verify: `uv run pytest -q` → 25 passed. Exit: `src/` contains only `engine/`.
Rollback: `git revert`.

### S1 — Package skeleton, settings, tooling (serial, default model) — depends on S0
Tasks: build backend (hatchling) so `import engine` works without `sys.path`; deps `pandera[geopandas]`,
`pydantic-settings`, `typer`, `pyarrow`; ruff config; `engine/config.py` with `Settings`
(`ENGINE_DATA_DIR`, default `../data`; `raw_dir`, `silver_dir`, `manifest_dir`); CLI entry point `engine`.
Tests: settings read env var; missing raw dir → clear error (REFACTOR_SPEC #6); static test: no absolute
paths / `sys.path` in `src/engine` (#4, #5).
Exit: `uv run engine --help` works.

### S2 — Canonical contracts (serial, strongest model) — depends on S1
Tasks: `schemas.py` with one pandera `DataFrameModel` per table above (dtypes, nullability, value checks:
`cmun` 5 digits starting `28`, `refcat` 14 alphanumerics, areas ≥ 0, population ≥ 0, CRS 25830);
`io.write_table(df, table, cmun)` validates then writes GeoParquet; `io.read_table`.
Tests: each contract accepts a valid frame and rejects one bad example per rule; round-trip write/read.

### S3 — Cadastre CAT adapter from the official spec (serial, strongest model) — depends on S2
Context: `catastro_fin_cat_2006.pdf` (in `data/raw/28_R_.../`). Files are ISO-8859-1, 999-char lines.
Record 11: refcat 31-44, INE municipality 81-83, land area 296(10), built area 306(7), X 334(9, 2 dec), Y 343(10, 2 dec).
Record 15: class 29-30, refcat 31-44, seq 45-48, year 372(4), use key 428(1), built area 442(10).
The legacy parser (`legacy/src/data_processing/ingestion/cat_parser_official.py`) reads wrong offsets
(refcat came out as `596S      28Madrid`); do **not** port it — write from the spec.
Tasks: `sources/cadastre_cat.py` → `cadastral_parcels`, `cadastral_units`; derived `parcel_attributes`
(dwellings = count of units with use `V`).
Tests: fixture of ~10 real lines from Carabaña (`tests/fixtures/raw/28035U_sample.CAT`), exact field values;
full Carabaña file → 1,735 parcels, 2,425 units, all refcats 14 chars.

### S4 — Geometry and statistics adapters (parallelizable after S2; default model)
- S4a `sources/cadastre_shp.py`: read `PARCELA` from the municipality ZIP (urban `uA` and rustic when present),
  normalize refcat, area; → `parcels`.
- S4b `sources/boundaries.py`: `muni2024`, `secc2024` (+ `dist2024`) → `municipalities`, `census_sections`.
- S4c `sources/census.py`: parse hierarchical `Censo_2021.csv` (semicolon, 3-level rows) → `section_population`;
  `ine_poblacion_municipal/poblacion.csv` (`28035 Carabaña;Total;2024;2.352`) → `municipal_population`.
- S4d `sources/facilities.py`: hospital, centrosalud, farmacias, educapu/educapr/educase → `facilities`;
  join curated `reference/hospitales_capacidad.csv` (capacity, ownership, subtype) by normalized name.
Tests: small excerpts per source; checks on totals (Censo: sections of 28035 sum to its municipality row).

### S5 — Pipeline, manifest and CLI (serial, default model) — depends on S3, S4
Tasks: `pipeline.py` — one build function per table, registry with dependencies, municipal partitioning;
`engine ingest --muni 28035 [--muni ...] | --all`, `engine tables` (row counts per table/municipality);
manifest with source sha256, row counts, contract status, duration. Cross-table checks:
parcels↔cadastral_parcels refcat match rate (report), section population sum = Censo municipal total.
Asset-shaped functions so Dagster can wrap them later (ADR-0003).

### S6 — End-to-end on Carabaña + docs (serial, default model) — depends on S5
Tasks: `tests/integration/test_ingest_carabana.py` (marker `data`, skipped if raw data missing):
run ingest into a tmp data dir, assert contracts, counts, CRS, refcat match ≥ 95 %.
Update `docs/ONBOARDING.md`, `docs/DATA.md`, `CLAUDE.md`, `REFACTOR_SPEC.md` (#4-#6), ADRs.
Review gate: `ecc:python-reviewer` sub-agent on `src/engine`; fix CRITICAL/HIGH.
Exit: `uv run engine ingest --muni 28035` builds all tables in < 2 min; push to GitHub.

## Dependency graph
```
S0 → S1 → S2 → S3 ─┐
              └→ S4a, S4b, S4c, S4d ─┴→ S5 → S6
```

## Execution decision
Single agent, single session. Reasons: the steps share `schemas.py`, `pyproject.toml` and the test
layout; each adapter is small (≈100-200 lines) so a cold sub-agent would spend more re-deriving context
than writing code; the critical knowledge (CAT offsets, source quirks) is already in this session.
Sub-agents are used only where an independent view adds value: adversarial review of this plan and
code review of `src/engine` in S6.

## Out of scope (later blueprints)
Stage 2: dasymetric (with dwellings), K-means, SCHAC2, 2SFCA ports; travel times (r5py); validation by
held-out census sections; Dagster; DuckDB marts. Stage 3: PostGIS, PMTiles, API, web.

## Plan mutation log
- (none yet)
