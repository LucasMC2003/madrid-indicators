# ADR-0002: Canonical data model as validated GeoParquet tables, not class instances

**Date**: 2026-12-01
**Status**: accepted
**Deciders**: Lucas Monzón (author), Claude

## Context
The thesis (§4.2) defines an abstract hierarchy Municipality → CensusSection → Node so that heterogeneous
inputs and all models share one output structure. The legacy code implements it as Python objects built
one by one and exchanged as CSV files with ad-hoc columns (`nucleus_x`, `terrain`).

## Decision
The canonical model is a set of tables (`municipalities`, `census_sections`, `parcels`, `facilities`,
`population_nodes`, ...) in EPSG:25830, each with a pandera contract, stored as GeoParquet partitioned by
municipality. One adapter per raw source produces these tables; every model reads and writes them.

## Alternatives Considered
### Keep the class hierarchy (`Node` dataclass lists)
- **Pros**: mirrors the thesis text literally.
- **Cons**: slow for 10^5-10^6 rows, not readable by SQL/web tools, no schema enforcement.
- **Why not**: the hierarchy is a data model, not a runtime object graph.
### PostGIS from the start
- **Pros**: SQL, spatial indexes, multi-user.
- **Cons**: server to run for a batch pipeline; heavier tests.
- **Why not**: GeoParquet is enough for stage 1-2; PostGIS is added in stage 3 for serving.

## Consequences
### Positive
- Vectorized processing; readable from GeoPandas, DuckDB, QGIS and the future web stack.
- Contracts make invariants (CRS, keys, population ≥ 0) executable.
### Negative
- Schema changes require updating contracts and tests.
### Risks
- pandera/GeoParquet compatibility with pandas 3. Mitigation: round-trip tests in S2.
