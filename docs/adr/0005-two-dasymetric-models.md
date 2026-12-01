# ADR-0005: Keep the thesis land-use dasymetric and add a dwellings dasymetric

**Date**: 2026-12-01
**Status**: accepted
**Deciders**: Claude; accepted by the author on 2026-12-02

## Context
The thesis dasymetric (`parcel_based_dasymetric.py`) spreads the municipal population over parcels by a
land-use weight × parcel area, after a 4-strategy cascade that invents land uses for unmatched parcels.
Stage 1 now provides correct refcat joins, dwellings per parcel (CAT record 15) and census-section
populations. Replacing the method would mix bug-fix effects with method effects in the recomputed results.

## Decision
We implement two models with the same contract: `dasymetric_landuse` (thesis method; cascade dropped as a
bug, exact municipal total) and `dasymetric_dwellings` (addition: section totals allocated by dwellings,
with documented fallbacks). Results report both, labelled `thesis` and `addition`.

## Alternatives Considered
### Replace with dwellings only
- **Pros**: better proxy, less code.
- **Cons**: cannot separate bug-fix from method effects; departs from the thesis.
- **Why not**: the thesis is the reference to reproduce.
### Port the legacy cascade unchanged
- **Pros**: maximal fidelity.
- **Cons**: reproduces invented land uses and fuzzy matching (3.5 % real joins).
- **Why not**: it is a bug, not a method.

## Consequences
### Positive
- Thesis results can be recomputed with fixes only; the addition shows the value of the better proxy.
### Negative
- Two dasymetric variants to maintain and explain.
### Risks
- Readers confuse them. Mitigation: `label` column and naming in every output.
