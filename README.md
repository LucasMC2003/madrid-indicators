# madrid-indicators

Geospatial engine and website that measure hospital accessibility in the Community of Madrid. It was built for
the bachelor thesis *Development of life quality indicators on Madrid* (Applied Mathematics and Computation,
Universidad Carlos III de Madrid, 2025).

The engine estimates where people live (dasymetric, K-means and SCHAC2 population models) and computes
two-step floating catchment area indicators (2SFCA and E2SFCA) per census section, basic health zone and
municipality. The website, **Alcance**, shows them on a map, in tables and in municipal fact sheets.

## Repository layout
| Path | Contents |
|---|---|
| `src/engine/` | Python package: raw source adapters, population models, indicators, evaluation, export |
| `configs/` | Model parameters (`configs/models/<name>.toml`) |
| `reference/` | Small curated reference tables (hospital capacity crosswalk) |
| `tests/` | Unit and integration tests and their fixtures |
| `web/` | Alcance: Next.js static site that reads one published data version |
| `docs/` | Data sources, data product, licensing, architecture decisions (`docs/adr/`) and change log |
| `plans/` | Implementation plans of the restructuring |

## Quick start
Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run engine --help
```

The commands are `ingest` (canonical tables), `model` (population models), `evaluate` (benchmarks), `runs`,
`tables`, `info` and `export` (public data version). [`docs/ONBOARDING.md`](docs/ONBOARDING.md) explains a typical
run, and [`web/README.md`](web/README.md) explains how to build and serve the website locally.

## Data
The raw data is **not** in this repository. It lives in `../data/` (or `ENGINE_DATA_DIR`), and
[`docs/DATA.md`](docs/DATA.md) lists every source and how to obtain it. The test suite runs without it: tests that
need the raw data are marked `data`, and tests that need the private Carabaña fixtures are marked `private`. Both
are skipped when their folders are missing.

The committed Catastro fixtures are synthetic. The Catastro licence does not allow publishing original records,
parcel geometry or parcel-level values; see [`docs/LICENSING.md`](docs/LICENSING.md).

## Licence
The code is released under the [MIT licence](LICENSE).

The data the engine reads and the data versions it publishes keep the terms of their sources: INE, Dirección
General del Catastro, Comunidad de Madrid, Ministerio de Sanidad and OpenStreetMap contributors (via Protomaps).
[`docs/LICENSING.md`](docs/LICENSING.md) states each licence and the credit that must accompany the data.
