# ADR-0006: Reproduce the thesis benchmarks and add a census hold-out validation

**Date**: 2026-12-01
**Status**: accepted
**Deciders**: Claude; accepted by the author on 2026-12-02

## Context
The thesis model benchmark (§4.3.5) compares population surfaces with a POI-proximity "ground truth";
its published runs used invented or random POIs and a normalization bug (CHANGELOG #1-#3). The indicator
benchmark (§3.7.2) used a synthetic reference (#5). Proximity to services measures something different
from population, so it is a weak reference.

## Decision
We implement both thesis benchmarks faithfully with real data and the bugs fixed (`label = thesis`), and
add (`label = addition`): KDE(dasymetric) vs KDE(model) surfaces, and a census hold-out that predicts each
section of multi-section municipalities from the municipal total and the model's proxy, against
area-weighted and built-area baselines, reporting WAPE and population-weighted MAE.

## Alternatives Considered
### Only the thesis benchmarks
- **Pros**: minimal scope.
- **Cons**: no independent check against real counts.
- **Why not**: Censo 2021 by section is available and is the natural reference.
### Replace the thesis benchmarks
- **Why not**: the thesis must be reproducible and comparable.

## Consequences
### Positive
- Results become checkable against an independent reference.
### Negative
- More metrics to explain.
### Risks
- Hold-out at section level only validates the proxy one scale up; stated in the report.
