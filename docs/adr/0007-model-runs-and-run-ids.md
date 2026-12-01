# ADR-0007: Model outputs are keyed by run_id, with a model_runs registry

**Date**: 2026-12-01
**Status**: accepted
**Deciders**: Claude; accepted by the author on 2026-12-02

## Context
The thesis compares models and parameterizations (k-selection variants, SCHAC2 thresholds). Keys of
`model + node_id` would make runs overwrite each other and hide which parameters produced a result.

## Decision
Every model or indicator run gets `run_id` = short hash of (model, params, seed, code version, input
manifest hash), recorded in an append-only `model_runs` table with its parameters. Output tables are
partitioned by `run_id` then `cmun`. Parameters live in `configs/models.toml` (stdlib `tomllib`).

## Alternatives Considered
### One output per model, overwritten
- **Why not**: loses comparisons and provenance.
### MLflow
- **Pros**: UI, artifacts.
- **Cons**: new service and dependency.
- **Why not**: a table is enough for now (ADR-0003 spirit).

## Consequences
### Positive
- Reproducible, comparable runs; stable ids for the stage 3 product.
### Negative
- Readers must pick a run; CLI helpers list the latest per model.
