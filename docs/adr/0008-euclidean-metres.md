# ADR-0008: Accessibility uses Euclidean distance in metres (travel times deferred)

**Date**: 2026-12-01
**Status**: accepted
**Deciders**: Claude; accepted by the author on 2026-12-02

## Context
Thesis §4.4 describes catchments and decay in minutes of travel time, but the implementation used
Euclidean distances with parameters labelled in seconds (3600, 1800), i.e. 3.6 km and 1.8 km.

## Decision
We keep Euclidean metres and the legacy values as defaults, renamed `d0_m = 3600`, `beta_m = 1800`, `k = 3`,
and state the deviation from the thesis text in CHANGELOG. Network travel times (r5py with OSM + CRTM
GTFS) are a later addition behind the same cost-matrix interface.

## Alternatives Considered
### Travel times now (r5py/OSRM)
- **Pros**: matches the thesis text, more realistic.
- **Cons**: Java/OSM/GTFS setup, new dependency, slower; changes every number.
- **Why not**: first reproduce the thesis as implemented, then improve.

## Consequences
### Positive
- Comparable with the thesis implementation; simple and fast.
### Negative
- Ignores network barriers (M-30, rivers, rail).
