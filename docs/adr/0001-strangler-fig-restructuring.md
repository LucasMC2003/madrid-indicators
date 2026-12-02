# ADR-0001: Restructure with a strangler fig, not a rewrite or in-place refactor

**Date**: 2026-12-01
**Status**: accepted
**Deciders**: Lucas Monzón (author), Claude

## Context
The 2025 codebase (~30k lines) mixes valuable algorithms (SCHAC2, adaptive KDE, 2SFCA, metrics) with
ad-hoc structure: ~50 per-municipality scripts, `sys.path` hacks, duplicated packages and CSV contracts.
The target architecture (adapters, canonical tables, contracts, CLI) differs from the current one.

## Decision
We build a new package `src/engine` next to the old code, which is frozen in `legacy/`. Valuable
algorithms are ported one at a time behind tests (golden masters, hand-computed cases); structure is
written from scratch. `legacy/` is deleted once the CLI reproduces a full municipality.

## Alternatives Considered
### Refactor in place
- **Pros**: no duplication; history stays on the same files.
- **Cons**: both architectures coexist for months; old decisions leak into the new design.
- **Why not**: the gap between current and target structure is too large.
### Rewrite from scratch
- **Pros**: clean design from day one.
- **Cons**: re-implements and re-debugs the algorithms; loses comparability with thesis results.
- **Why not**: the mathematical core is the most expensive and most valuable part.

## Consequences
### Positive
- Always a working version; every ported piece is tested against legacy output.
### Negative
- Temporary duplication of concepts between `legacy/` and `src/engine`.
### Risks
- Legacy never gets deleted. Mitigation: deletion is the exit criterion of phase 4.

## Outcome (2026-12-02)
Exit criterion met at the end of phase 3, stage 2 (S11): `legacy/` deleted after every model, indicator and
benchmark was ported to `src/engine` and pinned by engine tests (the `expected_legacy*` fixtures stay as
golden masters). Legacy source: `git log -- legacy/`; its untracked results: `../legacy_results/`.
