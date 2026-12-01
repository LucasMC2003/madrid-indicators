# ADR-0003: Asset-shaped pipeline functions; defer Dagster

**Date**: 2026-12-01
**Status**: proposed
**Deciders**: Claude (pending author review)

## Context
A professional data platform would orchestrate tables as Dagster assets. Today the project has one
developer, a handful of tables and runs on a laptop.

## Decision
Each table is built by a pure function with explicit inputs, registered with its dependencies, and run
by a small CLI (`engine ingest`). The functions are written so that wrapping them as Dagster assets later
is mechanical. Dagster is adopted when we process all 179 municipalities on a schedule.

## Alternatives Considered
### Dagster now
- **Pros**: lineage UI, partitions, retries, scheduling.
- **Cons**: extra service and concepts before they pay off.
- **Why not**: YAGNI for a single developer and a few tables.
### Makefile / Snakemake
- **Pros**: minimal.
- **Cons**: file-based targets fit poorly with partitioned tables and contracts.
- **Why not**: a Python registry is equally small and keeps types.

## Consequences
### Positive
- No new infrastructure; fast tests.
### Negative
- No UI for lineage until Dagster arrives; the manifest JSON covers the minimum.
### Risks
- Functions acquire hidden side effects. Mitigation: build functions return DataFrames; only `io` writes.
