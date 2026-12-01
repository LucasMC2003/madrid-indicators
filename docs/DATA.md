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
