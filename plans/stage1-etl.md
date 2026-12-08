# Blueprint — Stage 1: ETL of population and geographic data

> Project: madrid-indicators (`Engine/`, repo `LucasMC2003/madrid-indicators`, branch `main`).
> Objective: replace the legacy ingestion with a data-engineering pipeline that turns raw open data
> into **validated canonical tables (GeoParquet, "silver" layer)** for any municipality of the
> Community of Madrid. Strategy: strangler fig (ADR-0001), tables not classes (ADR-0002).
> Spec: thesis §3.2 (CRISP-DM data understanding/preparation) and §4.2 (common Node schema).
> Mode: direct commits on `main` (solo project; CI arrives in phase 5).
> Created 2026-12-01, revised after adversarial review the same day (see mutation log).
> Stage 2 (models/indicators) and stage 3 (web) get their own blueprints.

## Invariants (checked after every step)
- `uv run pytest -q` is green, including the Carabaña golden masters.
- `uv run ruff check src/engine tests` is clean.
- No absolute paths and no `sys.path` manipulation in `src/engine` (tested).
- Raw data is read-only; nothing under `data/raw` is modified.
- Every table passes its contract before it is written; writes are atomic (temp file + rename).
- Source quirks discovered in a step are written to `docs/DATA.md` in that step (cold-start rule).

## Layers and layout
```
../data/
  raw/                                  immutable downloads (bronze), never modified
  silver/<table>/region/part-0.parquet  region-wide tables
  silver/<table>/cmun=<INE5>/part-0.parquet  municipality-partitioned tables (hive layout)
  manifests/<run-id>.json               sources (sha256 cached by size+mtime), row counts,
                                        contract results, reference years, schema_version, duration
Engine/src/engine/
  config.py     Settings: data dir, source paths (one canonical tree per source)
  schemas.py    contract registry: pandera model + partitioning (region|cmun) + reference year + version
  io.py         write_table / read_table (validate, atomic write, schema_version in metadata)
  sources/      cadastre_cat.py, cadastre_shp.py, boundaries.py, census.py, facilities.py
  pipeline.py   asset-shaped build functions + registry (ADR-0003)
  checks.py     cross-table checks reported in the manifest
  cli.py        engine info | ingest --muni 28035 [--muni ...] | --all | tables
Engine/reference/hospitales_capacidad.csv  curated by the author, versioned, joined by POI id
```

## Canonical tables
All geometry EPSG:25830 (asserted, not assumed). Each table records its reference year.

| Table | Partition | Grain / key | Columns | Source (year) |
|---|---|---|---|---|
| `municipalities` | region | `cmun` | `name`, `geometry` | IECM muni2024 (2024) |
| `census_sections` | region | `section_id` (10 digits) | `cmun`, `district_id`, `geometry` | IECM secc2024 (2024) |
| `section_population` | region | `section_id` | `cmun`, `population`, `year` | INE Censo 2021 (2021) |
| `municipal_population` | region | `cmun`, `year` | `population`, `section_total`, `section_gap` | INE Censo 2021 + padrón 2022-2024 |
| `facilities` | region | `facility_id` | `kind`, `cmun`, `name`, `capacity`, `ownership`, `subtype`, `geometry` | Nomecalles + curated capacity |
| `parcels` | cmun | `refcat` (14) | `cmun`, `area_m2`, `geometry` | Catastro SHP PARCELA (2025-01-17) |
| `cadastral_parcels` | cmun | `refcat` | `cmun`, `source` (U/R), `land_area_m2`, `built_area_m2`, `x`, `y` | Catastro CAT rec. 11 |
| `cadastral_units` | cmun | `refcat`, `unit_seq`, `source` | `use_code`, `built_area_m2`, `year_built` | Catastro CAT rec. 15 |
| `parcel_attributes` | cmun | `refcat` | `dwellings`, `residential_area_m2`, `dominant_use` | derived from rec. 15 |
| `parcel_sections` | cmun | `refcat`, `section_id` | `overlap_share` (Σ per parcel = 1) | overlay parcels × census_sections |

`population_nodes` (thesis Node, §4.2) is a **stage 2 output**; its contract is declared in stage 2.

Known source facts (verified 2026-12-01, to be kept in `docs/DATA.md`):
- CAT: ISO-8859-1, 999-char lines, one U and one R file per municipality. Record counts for 28035U
  (from `cut -c1-2 | sort | uniq -c`): 11 → 1,735; 13 → 3,223; 14 → 6,484; 15 → 2,425; 16 → 103; 17 → 174.
  `cmun = "28" + INE code at positions 81-83 (rec. 11)`, asserted equal to the file name prefix.
- SHP: canonical tree `28_UA_17012025_SHP/<INE5>uA <DGC5> <NAME>/<...>_PARCELA.ZIP`. Ignore
  `extracted_shapefiles/` and the loose `PARCELA.SHP` copies in the Alcobendas/Leganés folders.
- Censo 2021 CSV: UTF-8, `;`, 3-level hierarchy (municipality / district / section), 4,417 sections,
  2021 section codes. Carabaña: municipality 2,169, its single section 2,166 (gap 3, INE perturbation).
- Padrón CSV: `28035 Carabaña;Total;2024;2.352` with `.` as thousands separator.
- Boundaries are 2024 vintage; section codes may differ from Censo 2021 codes (reported, see S4c).

## Steps
Each step: write the contract(s) and tests first (RED), then the code (GREEN), commit, update DATA.md.

### S0 — Freeze legacy code — depends on nothing
Tasks: `git mv` `src/{data_processing,indicator_engine,visualization,shared,processed_data,__init__.py,main.py}`
→ `legacy/src/`; root scripts, `monitor_batch.sh`, `municipality_population_2021.csv` → `legacy/scripts/`.
pytest `pythonpath = ["legacy/src"]`. Fix CLAUDE.md: legacy scripts are reference only and no longer runnable in place.
Verify: `uv run pytest -q` (32 passed). Exit: `src/` contains only `engine/`.

### S1 — Package skeleton, settings, CLI — DONE (e345cc5)
Verified: pandera 0.36 validates GeoDataFrames and GeoParquet round-trips with pandas 3.1 / geopandas 1.2
(review finding H5 closed).

### S2 — Contract registry and IO — depends on S1
Tasks: `schemas.py` registry (`TableSpec`: name, pandera model, partitioning, reference year, version) with
shared checks (CRS 25830 as dataframe-level check, `cmun` `^28\d{3}$`, `refcat` `^[0-9A-Z]{14}$`);
`io.write_table` (validate → temp file → rename, `schema_version` in Parquet metadata), `io.read_table`.
Tests: `tests/unit/test_io.py` round trip for both partitionings; wrong CRS and bad keys rejected; partial
writes never visible. Verify: `uv run pytest tests/unit/test_io.py -q`.

### S3 — Cadastre CAT adapter from the official spec — depends on S2
Spec: `raw/28_R_17012025_CAT_descomprimidos/catastro_fin_cat_2006.pdf`.
Rec. 11: refcat 31-44, INE 81-83, land area 296(10), built area 306(7), X 334(9, 2 dec), Y 343(10, 2 dec).
Rec. 15: class 29-30, refcat 31-44, seq 45-48, year 372(4), use key 428(1), built area 442(10).
Do not port `legacy/src/data_processing/ingestion/cat_parser_official.py` (wrong offsets, ADR-0004).
Tasks: contracts + `sources/cadastre_cat.py` → `cadastral_parcels`, `cadastral_units` (U and R), derived
`parcel_attributes` (dwellings = units with use `V`).
Tests: `tests/fixtures/raw/28035U_sample.CAT` (≈10 lines; real until 2026-12-09, now synthetic references, addresses and coordinates), exact field values; full 28035U file →
1,735 parcels and 2,425 units (counts from the raw file, see above). Verify:
`uv run pytest tests/unit/sources/test_cadastre_cat.py -q`.

### S4a — Boundaries — depends on S2
`sources/boundaries.py`: muni2024, secc2024 → `municipalities`, `census_sections`; read `.cpg`, assert PRJ is 25830.
Verify: `uv run pytest tests/unit/sources/test_boundaries.py -q`; 179 municipalities, 4,480 sections.

### S4b — Census and padrón — depends on S2
`sources/census.py`: Censo 2021 → `section_population`; Censo municipal rows + padrón → `municipal_population`
with `section_total` and `section_gap = population - section_total` (multiple of 3, either sign).
Verify: `uv run pytest tests/unit/sources/test_census.py -q`; Carabaña 2,169 / 2,166 / 3.

### S4c — Section vintage check — depends on S4a, S4b
`checks.py`: share of `section_population.section_id` without a 2024 geometry, overall and per municipality;
written to the manifest. If > 0 for a test municipality, record it in DATA.md and plan a crosswalk
(INE 2021 section boundaries) for stage 2 before held-out validation.
Verify: `uv run pytest tests/unit/test_checks.py -q`.

### S4d — Cadastral parcels (SHP) and parcel ↔ section overlay — depends on S2, S4a
`sources/cadastre_shp.py`: `PARCELA` from the canonical ZIP, DBF encoding from `.cpg` (default ISO-8859-1),
inspect DBF fields to flag non-parcel polygons; → `parcels`. Then `parcel_sections` by area-weighted overlay
with `census_sections` (Σ shares per parcel = 1 ± 1e-6).
Verify: `uv run pytest tests/unit/sources/test_cadastre_shp.py -q`.

### S4e — Facilities — depends on S2, S4a
`sources/facilities.py`: `raw/hospital/` (canonical; `ceduca_t/hospital/` ignored), `centrossalud/`, `farmacias/`,
`ceduca_t/{educapu,educapr,educase}` → `facilities` (`cmun` from `CMUN` field, checked against `municipalities`).
Copy `hospitales_capacidad.csv` to `reference/` and add a `facility_id` column (Nomecalles `CODIGO`) once;
join by id. Report curated rows without a point and hospitals without capacity.
Verify: `uv run pytest tests/unit/sources/test_facilities.py -q`.

### S5a — Pipeline registry and manifest — depends on S3, S4a-S4e
`pipeline.py`: build functions return DataFrames (only `io` writes), registry with dependencies, region tables
built once per run, municipal tables per `cmun`; `checks.py` cross-table checks: refcat match rate CAT↔SHP
(excluding flagged polygons), CAT X/Y inside parcel rate, parcel_sections share sums, section gap,
section vintage. Manifest with cached sha256.
Verify: `uv run pytest tests/unit/test_pipeline.py -q` (uses tiny fixtures).

### S5b — CLI — depends on S5a
`engine ingest --muni 28035 [--muni ...] | --all`, `engine tables`. Verify: `uv run engine ingest --muni 28035`
then `uv run engine tables`.

### S6 — End-to-end on Carabaña and El Álamo + docs + review — depends on S5b
`tests/integration/test_ingest.py` (marker `data`, skipped without raw data), into a tmp data dir:
- Carabaña (28035): 1 section; contracts, counts, CRS, refcat match ≥ 95 % of eligible parcels.
- El Álamo (28004): 4 sections; parcel_sections sums, section vintage, section gap multiple of 3.
Docs: ONBOARDING, DATA, CLAUDE.md, REFACTOR_SPEC (#4-#6 PASS), ADR statuses.
Review gate: `ecc:python-reviewer` sub-agent on `src/engine`; fix CRITICAL/HIGH.
Exit: both municipalities ingest in < 2 min each; push to GitHub.

## Dependency graph
```
S0 ─┐
S1 → S2 → S3 ──────────────────────────────┐
        ├→ S4a ─┬→ S4c (needs S4b) ─────────┤
        ├→ S4b ─┘                           ├→ S5a → S5b → S6
        ├→ S4a → S4d ───────────────────────┤
        └→ S4a → S4e ───────────────────────┘
```

## Execution decision
Single agent, single session (confirmed by the review): steps share `schemas.py`, `pyproject.toml` and the
test layout, so parallel writers would conflict, and each adapter is small. Source knowledge is persisted in
`docs/DATA.md` so any later session can resume cold. Sub-agents only for independent review (plan: done;
code: S6).

## Out of scope (later blueprints)
Stage 2: dasymetric (dwellings + parcel_sections), K-means, SCHAC2, 2SFCA ports; INE 2021 section crosswalk if
needed; travel times (r5py); held-out validation; Dagster; DuckDB marts; building footprints (CONSTRU) only if
the dasymetric model needs them. Stage 3: see `plans/stage3-web.md` (static site + PMTiles; PostGIS/API deferred to stage 3b).

## Plan mutation log
- 2026-12-01 — adversarial review (architect sub-agent, strongest model). Applied: C1 `parcel_sections` +
  section vintage check (S4c); C2 unassigned population instead of equality; H1 region/cmun partitioning;
  H2 second municipality El Álamo (4 sections); H3 facility join by id, canonical hospital source; H4 U+R CAT,
  explicit `cmun` derivation, canonical SHP tree; H5 verified in S1; M1 verify lines; M2 contracts per
  adapter and smaller steps; M3 S4e depends on S4a; M4 hive layout, atomic writes, schema_version; M5 CRS/
  encoding asserted; M6 flag non-parcel polygons; M7 reference years; L1 "silver" only; L2 cached hashes;
  L3 CONSTRU dropped; L4 CLAUDE.md legacy wording (S0); L5 count provenance recorded.
- 2026-12-01 — S4b: the gap between municipal and section totals is INE confidentiality perturbation (multiples
  of 3, both signs), not unassigned people. Renamed `unassigned` → `section_gap`, no sign constraint.
- 2026-12-01 — S6 code review (`ecc:python-reviewer`): no CRITICAL. Fixed both HIGH: (1) municipalities are
  built, checked and released one at a time (bounded memory for `--all`); (2) the manifest is always
  written with `status` complete/failed and the error. Also fixed: missing CAT folder → `DataDirError`,
  deterministic `dominant_use`, `cmun` validated before building paths, unreadable hash cache ignored,
  clean CLI errors. Rejected #11: the dwellings without geometry are urban (`U`) *diseminados*, not rustic.

## Follow-ups (stage 1 backlog, from the code review)
- CAT parsing in chunks / typed columns (Madrid peaks at ~4.9 GB; fine on 16 GB, not on smaller machines).
- Staging directory + atomic swap per run, instead of status-marked manifests.
- `valid_polygons`: drop and report non-polygonal results of `make_valid`.
- Facility ids: add coordinates/ordinal to name-based ids; report dropped duplicates with geometry equality.
- `read_table`: check `engine.schema_version`, accept several cmuns and column selection.
- Index only the CAT files of the requested municipalities; wrap `BadZipFile`; numeric `CMUN`/`CODIGO` safety.
- Unit tests for the failure branches of every cross-table check; a reverse check (sections without people).
- Rustic cartography (`28_RA_...`) or CAT-point fallback for *diseminados* (stage 2 decision).
