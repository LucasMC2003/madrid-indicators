# Data product — public marts for the web map (stage 3)

Specification of what `engine export` publishes for the public map and fact sheets
(plan `plans/stage3-web.md`, ADR-0008 distance, ADR-0009 disclosure, ADR-0010 stack).
The web reads **only** these artifacts; anything not listed here is never published.

## Version scheme
- A data version is `<YYYYMMDD>-<run>`: export date (UTC) and a 12-hex run id of the region-wide
  accessibility run it publishes (e.g. `20261202-3fa9c41b07de`). A re-export of the same run on the same day adds
  `-<n>` (e.g. `20261202-695578a26ee9-2`). Tests and fixtures use any `[a-z0-9-]+` label.
- One immutable folder per version: `../data/public/<version>/` locally, `/<version>/` on R2 (ADR-0010).
  A folder is never rewritten; a correction is a new version. The site build pins one version.
- `manifest.json` lists: version, created, engine version, source run ids, parameters, sources with dates,
  attributions, licences, class breaks, disclosure rules and sha256 + size of every file.

## Folder layout
```
<version>/
  manifest.json
  tiles/indicators.pmtiles          layers: sections, zbs, municipalities, grid_250m, facilities
  sheets/municipalities/<cmun>.json one fact sheet per municipality
  index/search.json                 search index: municipalities, sections, ZBS, hospitals (point bbox)
  tables/{sections,zbs,municipalities,grid_250m,facilities}.csv   downloads (UTF-8, `,`, `.` decimal)
  schemas/*.schema.json             JSON Schemas generated from the pydantic models
```

## Marts (`engine.export.marts`)
Units: indicators are published **per 1,000 inhabitants** (raw score × 1000).
- **2SFCA** (`two_sfca`): hospital beds per 1,000 inhabitants of the catchment, catchment 3.6 km in straight line.
- **E2SFCA** (`e2sfca`, main layer): weighted beds (CNH beds + class bonus, public-ownership factor 1.2) with
  Gaussian decay (β = 1.8 km), the 3 nearest hospitals within 3.6 km, per 1,000 inhabitants. Weights in
  `manifest.parameters`: `bed_weight` 1, `class_bonus_weight` 0.3, class bonus 50 (general) / 20 (mental health) /
  30 (other), `ownership_factor_public` 1.2 (private and mutual 1).
- Demand: fine nodes of the thesis model (`dasymetric_landuse`) of all municipalities; supply: hospitals with
  CNH 2025 beds. Section/ZBS/municipality values are population-weighted means of node scores.
- Distances in metres; published coordinates WGS84 (EPSG:4326, 6 decimals); computation in EPSG:25830.

### `sections` — sección censal (2024 geometries; population Censo 2021)
| Field | Type | Meaning |
|---|---|---|
| `section_id` | str(10) | INE code `28` + CMUN + district + section |
| `cmun`, `municipality` | str | INE municipality code and name |
| `zbs_code` | str/null | ZBS with the largest area overlap |
| `population` | int/null | Censo 2021 count ("Fuente: INE"); null for 2024 sections without a 2021 match |
| `e2sfca`, `two_sfca` | float/null | per 1,000 inhabitants; null when the section has no modelled population |
| `rank_region`, `rank_municipality` | int/null | 1 = best E2SFCA (min rank on ties) |
| `share_supply_outside_municipality` | float [0,1]/null | share of E2SFCA from hospitals in other municipalities |
| `nearest_hospital_id`, `nearest_hospital_m` | str, int | nearest hospital to the section's population centroid |
| `models` | object | per-model E2SFCA (`dasymetric_landuse`, `dasymetric_dwellings`, `kmeans`, `schac2`, `centroid`, `weighted_centroid`), null when not run |

### `zbs` — zona básica de salud (286, zonification of the source, padrón 2019)
`zbs_code`, `name`, `cmuns`, `population_est` (modelled, rounded to 5, "población estimada (modelo)"),
`population_padron_2019` (as published with the boundaries), `e2sfca`, `two_sfca`, `rank_region`,
`share_supply_outside_municipality`.

### `municipalities` — municipio (179)
`cmun`, `name`, `population_censo_2021`, `population_padron_2024`, `e2sfca`, `two_sfca`, `rank_region`,
`share_supply_outside_municipality`, `n_sections`, `n_hospitals`, `neighbours` (touching municipalities),
`community_border` (within 3.6 km of the Community boundary: hospitals outside it are not counted),
`models_available`.

### `grid_250m` — 250 m grid (ADR-0009)
`cell_id` (`E<x>N<y>`, lower-left corner in EPSG:25830 metres), `cmun` (majority of population),
`population_est` (modelled, **rounded to 5**), `band` (`10-49`, `50-99`, `100-249`, `250-499`, `500-999`, `1000+`).
Cells with < 10 estimated inhabitants or < 3 dwellings are suppressed, plus complementary suppressions;
suppressed cells are **omitted**. Complementary rule: within every census section and every municipality the
number of suppressed populated cells is never exactly one, so no single suppressed cell can be recovered by
subtracting published cells from a published total (tested in `tests/unit/export`).

### `facilities` — hospitals (CNH 2025)
`facility_id`, `name`, `cmun`, `beds` (installed beds), `ownership` (`public`/`private`/`mutual`),
`hospital_class` (CNH class), `n_services`; hospitals without CNH capacity have `beds = null` and do not
enter the indicators.

### Never published (ADR-0009)
Parcel-level values, population nodes of any model, KDE surfaces, K-means/SCHAC2 regions, evaluation surfaces.

## Class breaks
Fisher-Jenks (`mapclassify.FisherJenks`, k = 5) on section `e2sfca` and `two_sfca`, computed at export and
written to `manifest.json` (`class_breaks.<field>`); the legend shows the numeric ranges as text.

## Glossary (UI terms, Spanish)
| Term | Meaning |
|---|---|
| municipio | municipality (179) |
| sección censal | census section (INE) |
| zona básica de salud (ZBS) | primary-care area of the Comunidad de Madrid |
| población (Censo 2021) | published INE count |
| población estimada (modelo) | modelled value, rounded to 5 and banded |
| accesibilidad hospitalaria (E2SFCA) | main indicator |
| camas por 1.000 habitantes (2SFCA) | standard indicator |
| distancia en línea recta | no road network (ADR-0008) |
| área de influencia (3,6 km) | catchment |

## Attribution texts (map footer, fact sheets, manifest)
- Población: "Fuente: INE. Censo de Población y Viviendas 2021."
- Catastro: "Fuente: Dirección General del Catastro (Ministerio de Hacienda), datos a 17-01-2025. Elaboración propia
  a partir de datos transformados." Licence-tipo of the bulk download (Resolución DGC 23-03-2011): see
  `docs/LICENSING.md` (access date of the download still to be confirmed by the author).
- Límites, centros y ZBS: "Fuente de los datos: Comunidad de Madrid (Instituto de Estadística, Nomecalles;
  zonas básicas de salud, datos a 03-06-2024)." CC BY 4.0 (wording required by its reuse terms).
- Camas: "Ministerio de Sanidad, Catálogo Nacional de Hospitales 2025 (datos a 31-12-2024). Elaboración propia;
  no altera el significado de los datos."
- Mapa base: "© OpenStreetMap contributors (ODbL), Protomaps."
- Method: "Accesibilidad medida en distancia en línea recta (sin red viaria), área de influencia de 3,6 km.
  No incluye hospitales fuera de la Comunidad de Madrid."

## Inputs downloaded for stage 3 (2026-12-02, author approval)
| File | Source | Size | sha256 |
|---|---|---|---|
| `raw/zbs/zonas_basicas_salud.zip` | datos.comunidad.madrid, dataset `covid19_tia_zonas_basicas_salud` (CC BY 4.0), modified 2024-06-03 | 5,180,599 B | `52811db0…f2ab88692` |
| `basemap/madrid-20261201.pmtiles` | `pmtiles extract https://build.protomaps.com/20261201.pmtiles --bbox=-4.58,39.88,-3.05,41.17 --maxzoom=14` (Protomaps basemap v4.15.2, ODbL) | 58,155,124 B | `79d58880…f2a71e` |
| `basemap/glyphs/Noto Sans {Regular,Medium,Italic}/{0-255,256-511,8192-8447}.pbf` (9 files) | `https://protomaps.github.io/basemaps-assets/fonts/<fontstack>/<range>.pbf` (Noto Sans, OFL 1.1), synced next to the basemap by `web/scripts/sync-data.mjs` | 805,565 B | `../data/basemap/glyphs.sha256` |

Tools (Homebrew, author approval): tippecanoe 2.79.0, pmtiles CLI 1.31.2, pnpm 12.25.1.

## Region-wide run (T0b) — timings and memory
Local run on 2026-12-02 (Apple silicon laptop, `OMP_NUM_THREADS` unset; peak = maximum resident set size).

| Step | Command | Wall time | Peak memory |
|---|---|---|---|
| Stage 1 ingest, 179 municipalities | `uv run engine ingest --all` | 83 s | 4.2 GB |
| Fast models (dasymetric ×2, centroid ×2), 179 | `engine model --all --model …` | 48.5 s | 1.34 GB |
| K-means + SCHAC2, 178 (28079 skipped) | `engine model --all --model kmeans --model schac2 --max-nodes 20000` | 388 s | 1.58 GB |
| Per-model accessibility, 179 | `engine evaluate --muni <cmun> --evaluation indicator_benchmark` (loop) | 250 s | 1.73 GB |
| Region export (tiles, sheets, tables) | `engine export --version 20261202-695578a26ee9` | 101.7 s | 0.81 GB |

Madrid capital spike (28079, 122,061 populated fine nodes): dasymetric_landuse 1.7 s, dasymetric_dwellings 7.3 s,
centroid 2.2 s, weighted_centroid 3.4 s, K-means 3,480 s / 3.8 GB. SCHAC2 was reported as not finished in 1 h, but
its run (`5ee2ea31366c`) did write Madrid, so version `20261202-695578a26ee9` already carried K-means and SCHAC2
scores for 28079. Next largest municipality: 28065 with 14,304 nodes.

### T0c — K-means and SCHAC2 on Madrid (2026-12-02, `OMP_NUM_THREADS=1`)
Profiled with cProfile. K-means spent 89 % of its time in the weighted silhouette, which rebuilt the O(n²)
pairwise distances for each k; it now shares one distance pass across k. The results are bit-identical: the golden
master holds digests of 178 municipalities, Madrid included, written by the pre-T0c code
(`tests/integration/test_golden_master_region_aggregated.py`). SCHAC2 needed no change.

| Run | Before | After |
|---|---|---|
| K-means, 28065 (14,304 nodes) | 28.4 s / 0.71 GB | 4.0 s / 0.55 GB |
| K-means, Madrid 28079 (122,061 nodes) | 3,480 s / 3.8 GB | 90.4 s / 1.78 GB |
| SCHAC2, Madrid 28079 | 73.2 s / 2.16 GB (unchanged) | 73.2 s / 2.16 GB |
| K-means + SCHAC2, all 178 municipalities | 388 s (Madrid skipped) | 211 s (Madrid included) |
| `engine model --muni 28079 --model kmeans --model schac2` (+ fine run) | — | 130.6 s / 3.55 GB |
| `engine evaluate --muni 28079 --evaluation indicator_benchmark` | — | 4.7 s / 1.65 GB |
| `engine export --version 20261202-695578a26ee9-2` | 101.7 s / 0.81 GB | 80.1 s / 0.97 GB |

Budget, enforced by `tests/integration/test_madrid_budget.py` (`ENGINE_E2E=1`): K-means and SCHAC2 on Madrid
take under 300 s and 3 GB each, in separate processes. The Madrid rerun reproduced the earlier tables and fact
sheets byte for byte.

Local version `20261202-695578a26ee9-2` (not published) is the current one. Its tables and sheets are identical to
`20261202-695578a26ee9`; its search index adds the 92 hospitals. Version `20261202-695578a26ee9`: 13 MB; `indicators.pmtiles` 9.2 MB; 4,480 sections,
286 ZBS, 179 municipalities, 11,704 published grid cells, 92 hospitals; E2SFCA class upper bounds
2.01 / 5.044 / 16.023 / 58.167 / 350.464 per 1,000.
