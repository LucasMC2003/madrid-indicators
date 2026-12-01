# Data

Raw inputs are **not** stored in this repository (≈17 GB, mostly Catastro). They live in `../data/raw`
next to the repository (`Engine/Raw-data` is a symlink to it until the config layer from phase 3 reads
`ENGINE_DATA_DIR`). Small extracts needed by the tests are committed under `tests/fixtures/`.
Per-file schemas: `docs/data_inventory.md` (Aug 2025; its paths predate this layout).

All sources are public open data. Reuse conditions differ per publisher and require source
attribution: check each publisher's current terms before redistributing any file.

## Inventory (`data/raw`, as of 2026-12-01)
| Folder / file | Size | Content | Publisher (snapshot) |
|---|---|---|---|
| `28_U_17012025_CAT_descomprimidos/` | 14 GB | Cadastral alphanumeric data, urban (fixed-width `.CAT`, 179 municipalities) | Dirección General del Catastro (17-01-2025) |
| `28_R_17012025_CAT_descomprimidos/` | 1.4 GB | Same, rural; includes the format spec `catastro_fin_cat_2006.pdf` | Dirección General del Catastro (17-01-2025) |
| `28_UA_17012025_SHP/` | 954 MB | Cadastral cartography (parcels, `PARCELA.shp`) per municipality | Dirección General del Catastro (17-01-2025) |
| `extracted_shapefiles/` | 314 MB | Derived: shapefiles extracted by `archive_extractor.py` | generated |
| `muni2024/`, `dist2024/`, `secc2024/` | 24 MB | Municipality, district and census-section boundaries, 2024 | Instituto de Estadística de la Comunidad de Madrid |
| `population/` | 96 KB | Registered workers by municipality (`segsoc.*`) | Seguridad Social (INSS, ISM) via IECM |
| `ine_poblacion_municipal/` | 4 MB | Population per municipality and sex, 2023–2024 (`poblacion.csv`; `.numbers` is a copy) | INE |
| `Censo_2021.csv` | 140 KB | Census 2021 table | INE |
| `centrossalud/`, `hospital/` | 420 KB | Primary care centres and hospitals (points); see `Hospital-FuentesyNotas.txt` | Nomecalles, Comunidad de Madrid |
| `farmacias/`, `ceduca_t/` | 8 MB | Pharmacies and schools (POIs for the ground-truth surface) | Nomecalles, Comunidad de Madrid |
| `hospitales_capacidad.csv` | 4 KB | **Hand-curated** hospital capacity (beds, ownership, type) | author |

## How to obtain them again
- **Catastro**: Sede Electrónica del Catastro → bulk download (*descarga masiva*) of alphanumeric
  (CAT) and vector cartography (SHP) for province 28. Downloads are dated; this project used 17-01-2025.
- **Instituto de Estadística de la Comunidad de Madrid / Nomecalles**: boundaries 2024 and POI layers
  (health centres, hospitals, pharmacies, schools).
- **INE**: municipal population tables and Census 2021.

## Policy
- Raw data stays out of git: it exceeds GitHub limits (100 MB per file, repositories over ~1 GB are
  discouraged) and its owners already publish it, dated and versioned.
- Commit only small derived fixtures and hand-curated files such as `hospitales_capacidad.csv`.
- For citable reproducibility, publish the processed outputs of the case-study municipalities
  (dasymetric nodes, K-means/SCHAC2 nodes, indicator scores) on Zenodo with a DOI, linked from the README.

## Source quirks (verified during stage 1, keep updated)
### Catastro CAT (`engine.sources.cadastre_cat`)
- ISO-8859-1, fixed width, 999 characters per record, CRLF. Spec: `catastro_fin_cat_2006.pdf`.
- One urban (`U`) and one rustic (`R`) file per municipality; both are parsed (`source` column).
- **File names use the Catastro (DGC) municipality code, not INE.** Six municipalities differ:

  | File (DGC) | INE `cmun` |
  |---|---|
  | 28020 | 28021 |
  | 28021 | 28020 |
  | 28077 | 28901 |
  | 28184 | 28903 |
  | 28185 | 28902 |
  | 28900 (Madrid) | 28079 |

  `municipality_codes()` builds this table from the records; `cmun` always comes from record 11 pos. 81-83.
  SHP folders also use the DGC code (`28900uA 28267 MADRID`).
- Record counts for Carabaña (`cut -c1-2 | sort | uniq -c`): 28035U → 11: 1,735, 15: 2,425; 28035R → 11: 6,236, 15: 6,333.
- Use key (rec. 15 pos. 428, spec *Cuadro 2*): `A` storage/parking, `V` residential, `I` industrial, `O` offices,
  `C` commercial, `K` sports, `T` entertainment, `G` leisure/hospitality, `Y` health/welfare, `E` cultural,
  `R` religious, `M` urbanization works / unbuilt land, `P` singular building, `B` farm storage,
  `J` farm industry, `Z` agricultural.
  Carabaña has 1,741 residential units (dwellings) in 1,260 parcels.
- Madrid (28900U, 6.6 GB, 2.28 M units) parses in ~11 s with ~4.9 GB peak memory (records 01/11/15 only).
- The legacy parser read wrong offsets (refcat `596S      28Madrid`); see ADR-0004.
### Boundaries (`engine.sources.boundaries`)
- `muni2024`/`secc2024`: UTF-8 (`.cpg`), EPSG:25830, Polygon + MultiPolygon. 179 municipalities, 4,480 sections.
- `CMUN` is the 3-digit INE code; `CMUN4` adds the check digit. Section id = `28` + CMUN + CDDISTRITO(2) + CDSECCION(3).
- Some geometries are invalid (GDAL warns "organizePolygons() received an unexpected geometry"); they are
  repaired with `make_valid`, keeping polygonal parts only.
### Census and padrón (`engine.sources.census`)
- `Censo_2021.csv`: 4,417 sections (2021 codes), 179 municipalities. Totals do not add up exactly because
  INE perturbs published counts for statistical confidentiality: every gap is a multiple of 3, in either
  direction (municipality vs its sections: -18..+36, 93 of 179 municipalities; region 6,726,639 vs sum of
  municipalities 6,726,615). Stored as `section_gap`; stage 2 must allocate from section counts.
- `poblacion.csv` (padrón): years 1996-2024 except 1997 (blank `""`), a province row `28 Madrid`, sex
  breakdown (only `Total` is kept), `.` as thousands separator.
- Reference years differ by source: Censo 2021, padrón up to 2024, boundaries 2024, Catastro 2025-01-17.
- Section vintage: 41 Censo 2021 sections (31,335 people, 0.47 %) have no geometry in `secc2024`, mostly
  Madrid (27), Las Rozas (4), Alcalá (2), Leganés (2). Carabaña and El Álamo match fully. Reported by
  `checks.section_vintage`; a 2021↔2024 crosswalk is needed before validating those municipalities.
### Cadastral cartography (`engine.sources.cadastre_shp`)
- Only urban cartography (`uA`, `TIPO = U`) is present; rustic CAT parcels (`source = R`) have no geometry.
- `PARCELA.ZIP` has no `.cpg` (ISO-8859-1). Folder names and DBF `MUNICIPIO` use the DGC code.
- Duplicate `REFCAT` rows are dissolved into one parcel (Carabaña: 1,508 rows → 1,507 parcels).
- Match with CAT urban records (2026-12-01): SHP parcels found in CAT — Carabaña 100 %, El Álamo 100 %,
  Alcobendas 98.5 % (legacy parser: 3.5 %). CAT urban parcels with geometry — 86.9 %, 96.8 %, 96.9 %.
- `parcel_sections`: no parcel falls outside the 2024 sections in these three municipalities;
  7 (El Álamo) and 117 (Alcobendas) parcels are split across sections.
### Facilities (`engine.sources.facilities`)
- Canonical hospital layer: `hospital/` (`ceduca_t/hospital/` is a duplicate). 92 hospitals, 5 without `CODIGO`.
- `ceduca_t/educa*` declare UTF-8 in `.cpg` but mix ISO-8859-1 rows: read as ISO-8859-1 and repair
  mojibake per value (`_geo.repair_mojibake`). `educase` are coordination zones, not schools: excluded.
- Pharmacies: `CODIGO` 03011 appears twice (same pharmacy, Valdetorres del Jarama); the duplicate is dropped.
- `reference/hospitales_capacidad.csv` (5 hospitals, curated by the author) is joined by `facility_id`.
  Name matching was unreliable: "José Germain" has two points (CH0060, CH2669; beds assigned to CH0060,
  marked REVIEW) and "Quirónsalud Madrid" is "HOSPITAL QUIRONSALUD SUR" (CH0084) in the layer.
  The other 87 hospitals have no capacity yet (listed in the manifest).
- Dwellings without polygon: CAT urban records of *diseminados* (rustic-style refcats such as
  `001200100VK85E`, `28004A00900006`) have no geometry in the urban cartography. Carabaña: 225 of 1,741
  dwellings (171 parcels), El Álamo: 75 of 4,216. All but 3 have CAT coordinates (rec. 11 X/Y).
  Stage 2 options: download the rustic cartography (`28_RA_...`) or use the CAT point as fallback.

## Hospital capacity — candidate sources (researched 2026-12-01, nothing downloaded yet)
| Source | What it adds | Join to Nomecalles hospitals | Licence |
|---|---|---|---|
| Comunidad de Madrid, *Centros, servicios y establecimientos sanitarios* (datos.comunidad.madrid, CSV/CKAN, daily) | hospital type (`centro_tipo`), public/private (`dependecia_funcional`), services offered (→ specialty count), coordinates | exact: `CODIGO` = `centro_nro_registro` (e.g. CH0086); spatial for the 5 without code | CC BY 4.0 |
| Ministerio de Sanidad, *Catálogo Nacional de Hospitales* 2025 (`CNH_2025.xlsx`, ~0.5 MB, data at 31-12-2024) | installed beds, dependency, purpose, high-tech units, Concierto SNS | name + municipality (no shared code); REGCESS may give a code crosswalk | not explicit on the page |
| REGCESS hospital list (C1, monthly Excel) | possibly both national (CCN) and regional codes | to verify | to verify |
| Observatorio de Resultados del SERMAS | public centres only; per health centre: assigned population (primary-care capacity proxy) | name, to verify | to verify |

Not usable per hospital: SIAE (microdata anonymised), Instituto de Estadística datasets (aggregates).
Gaps: no open per-hospital ICU beds, operating rooms or physicians; CNH omits hospitals with ≤ 10 beds.
