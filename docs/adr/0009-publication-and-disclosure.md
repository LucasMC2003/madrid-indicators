# ADR-0009: Publication granularity and statistical disclosure control for the public map

**Date**: 2026-12-02
**Status**: accepted
**Deciders**: Claude; accepted by the author on 2026-12-02

## Context
The web map is public. Population comes from Censo 2021 (INE, perturbed in multiples of 3) and is spread to
parcels by our models. Fine-grained published counts could be differenced against section totals to recover
hidden values, and model intermediates (parcel nodes, KDE surfaces, cluster nodes) would be read as official data.

## Decision
- Census sections: publish the Censo 2021 count ("Fuente: INE") and the indicators.
- Grid: 250 m cells, estimated population rounded to 5 and shown as bands, labelled "población estimada (modelo)";
  cells with < 10 estimated inhabitants or < 3 dwellings are suppressed. A test proves suppressed cells cannot be
  recovered by subtracting published cells from the section total.
- Never published: parcel-level values, KDE surfaces, K-means/SCHAC2 nodes (model comparison only as per-section
  statistics in fact sheets).
- Every artifact carries the data version and source attributions.

## Alternatives Considered
### 100 m grid with exact counts
- **Why not**: high differencing and re-identification risk, false precision of a model estimate.
### Sections only
- **Pros**: no disclosure risk.
- **Cons**: large rural sections hide where people live.
- **Why not**: the banded 250 m grid adds detail with controlled risk.

## Consequences
- Positive: defensible publication for public administrations. Negative: less detail than the models produce.
- Risk: thresholds may need tuning after the region-wide run; changes require a new ADR.
