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
- Construction year (rec. 15): `0000` means unknown; Alcobendas 28006 has one unit with year `0187`
  (4965806VK4846S, unit 223, a garage; typo). Years outside 1000-2100 are stored as null.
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

## Hospital capacity — sources (researched and downloaded 2026-12-01)
| Source | What it adds | Join to Nomecalles hospitals | Licence |
|---|---|---|---|
| Comunidad de Madrid, *Centros, servicios y establecimientos sanitarios* (datos.comunidad.madrid, CSV/CKAN, daily) | hospital type (`centro_tipo`), public/private (`dependecia_funcional`), services offered (→ specialty count), coordinates | exact: `CODIGO` = `centro_nro_registro` (e.g. CH0086); spatial for the 5 without code | CC BY 4.0 |
| Ministerio de Sanidad, *Catálogo Nacional de Hospitales* 2025 (`CNH_2025.xlsx`, ~0.5 MB, data at 31-12-2024) | installed beds, dependency, purpose, high-tech units, Concierto SNS | name + municipality (no shared code); REGCESS may give a code crosswalk | not explicit on the page |
| REGCESS hospital list (C1, monthly Excel) | possibly both national (CCN) and regional codes | to verify | to verify |
| Observatorio de Resultados del SERMAS | public centres only; per health centre: assigned population (primary-care capacity proxy) | name, to verify | to verify |

Not usable per hospital: SIAE (microdata anonymised), Instituto de Estadística datasets (aggregates).
Gaps: no open per-hospital ICU beds, operating rooms or physicians; CNH omits hospitals with ≤ 10 beds.

### Downloaded (2026-12-01) to `raw/hospital_capacity/`
| File | Source URL | Size | sha256 |
|---|---|---|---|
| `cnh_2025/CNH_2025.xlsx` | sanidad.gob.es/estadEstudios/estadisticas/sisInfSanSNS/ofertaRecursos/hospitales/docs/CNH_2025.xlsx | 493,631 B | `052e3baa…cd1d146` |
| `cm_centros_sanitarios/centros_servicios_establecimientos_sanitarios_2026-12-01.csv` | datos.comunidad.madrid, dataset `centros_servicios_establecimientos_sanitarios` (CC BY) | 7,938,385 B | `2ad64c06…7b564c54b1` |

First inspection:
- Regional registry: 46,285 rows (centre × service), UTF-8 with BOM, `;`. 94 hospitals (`CH…`): 60 general,
  10 mental health, 9 other inpatient, 8 medium/long stay, 7 specialised; 38 public (CC.AA. health service),
  42 private for-profit, 11 private non-profit (Church), 3 mutual insurers. 7-90 services per hospital.
  Contains an entity `NIF` column: never copied to silver.
- CNH 2025 sheet `DIRECTORIO DE HOSPITALES`: 91 hospitals in Madrid, 20,664 beds; name, address, postcode,
  6-digit INE municipality (with check digit), beds, class C11-C190, functional dependency, complex membership.
  Sheet `ESTRUCTURA FUNCIONAL`: SNS agreement (concierto) and high-tech equipment counts.
- Name matching Nomecalles → CNH within the same municipality (token Jaccard): 70 of 92 ≥ 0.5, 10 between 0.25
  and 0.5, 12 below (e.g. Rey Juan Carlos, Quirón Madrid, Isabel Zendal) → expect ~20 manual reviews.
- **Curated thesis beds differ from CNH 2025**: Fuenlabrada 611 vs 413, Severo Ochoa 436 vs 386,
  Fundación Alcorcón 439 vs 401, Quirónsalud Sur 236 vs 81, José Germain 134 vs 134. Source of the curated
  figures unknown; to be decided by the author before stage 2 (affects thesis Table 6.2 / Fig. 6.11).

### Hospital capacity in the pipeline (`engine.sources.hospital_capacity`, decided 2026-12-01)
- Beds, ownership (`public`/`private`/`mutual`) and type come from **CNH 2025**; number of services from the
  regional registry (joined by `CH…` code). The Nomecalles → CNH link is `reference/hospital_cnh_crosswalk.csv`
  (92 rows): 77 by exact address, 11 by strong name (marked REVIEW), 1 manual (CH0093 Sanchinarro: Nomecalles
  stores "Calle de O?a"), 3 not in CNH (CH0067 Virgen de la Paloma, CH0108 Casaverde, Clínica San Vicente).
  The pipeline joins this file exactly; `propose_cnh_crosswalk()` regenerates a proposal for a new CNH year.
- Renamed or operator-named hospitals resolved by address: Gómez Ulla ("Centro Sanitario de Vida y
  Esperanza"), Rey Juan Carlos ("ID Salud Móstoles"), Isabel Zendal ("Servicio Madrileño de Salud"),
  Clínica SEAR → Hestia Madrid, Ruber Juan Bravo 39 → Hospital San Camilo, Hospital de Madrid → HM Madrid.
- Result: 89 hospitals, 20,535 beds (CNH Madrid total 20,664). Two CNH hospitals have no Nomecalles point
  (HM Hospitales 1989, Cobos de Segovia 4, 90 beds; Alm Univass, 39 beds): the layer is out of date; they
  would need geocoding to be added as supply points.
### Basic health zones (`raw/zbs/`, downloaded 2026-12-02)
- Only open polygon source found: the SHP inside dataset `covid19_tia_zonas_basicas_salud` (CC BY 4.0,
  file dated 2020-06-01, resource modified 2024-06-03). 286 zones, EPSG:25830, UTF-8.
- Fields: `codigo_geo` (3-digit zone code, unique within the region), `zona_basic` (name), `pob_pad19`
  (padrón 2019). Zonification predates later SERMAS changes; the UI names it "zonificación 2019".
- GDAL warns "organizePolygons() received an unexpected geometry" (as `muni2024`): repair with `make_valid`.
- The zip nests a second `zonas_basicas_salud.zip`; read the extracted `.shp`.
