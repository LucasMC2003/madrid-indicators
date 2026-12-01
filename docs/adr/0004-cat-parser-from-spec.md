# ADR-0004: Rewrite the Catastro CAT parser from the official spec

**Date**: 2026-12-01
**Status**: accepted
**Deciders**: Claude; accepted by the author on 2026-12-01

## Context
The legacy parser reads wrong fixed-width offsets: the cadastral reference of record 11 comes out as
`596S      28Madrid` instead of the 14 characters at positions 31-44, and area and coordinates are lost.
As a result only 53 of 1,508 Carabaña parcels matched their cartography and the dasymetric model fell
back to land-use inference for the rest. The official format (`catastro_fin_cat_2006.pdf`) is available.

## Decision
We write a new parser from the spec for records 11 (parcel) and 15 (property, with use key and built
area), tested field by field on real lines, and derive dwellings per parcel from record 15. The legacy
parser is not ported.

## Alternatives Considered
### Fix the legacy parser
- **Pros**: smaller diff.
- **Cons**: its record model and offsets are wrong throughout; fixing equals rewriting.
- **Why not**: no reusable part.
### Catastro INSPIRE GML services instead of CAT
- **Pros**: standard format, includes buildings and dwellings.
- **Cons**: new download and validation work; CAT files are already here.
- **Why not**: may be added later as a second adapter.

## Consequences
### Positive
- Correct refcat join between alphanumeric and cartographic data; dwellings available for stage 2.
### Negative
- Dasymetric outputs and every downstream thesis result change (recorded in CHANGELOG).
### Risks
- Spec drift in newer CAT versions. Mitigation: header record (01) version check.
