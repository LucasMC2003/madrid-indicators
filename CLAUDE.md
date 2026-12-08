# Project Instructions — Geospatial Indicator Engine (TFG)

Bachelor thesis engine: population models (dasymetric, K-means, SCHAC2) and healthcare accessibility
(2SFCA) for the Community of Madrid. Methodology spec: `../Memoria final/Development of life quality indicators on Madrid.pdf`.

- Current state: `docs/ONBOARDING.md`
- Target state, journeys and test plan: `docs/REFACTOR_SPEC.md` (update its status table as tests land)
- Raw data inventory, sources and their quirks: `docs/DATA.md` (add every new quirk you find)
- Public data product (marts, version scheme, attributions): `docs/DATA_PRODUCT.md`
- Reuse terms of every published source (Catastro licence-tipo): `docs/LICENSING.md`
- Release runbook (Cloudflare Pages + R2, pre-release checklist): `docs/RELEASE.md`
- Plans: `plans/` (blueprints); architecture decisions: `docs/adr/`
- Findings that change thesis results: `docs/CHANGELOG.md`

## Tech Stack
Python 3.12, uv, geopandas/shapely/pyproj, pandas 3, numpy, scikit-learn, scipy, scikit-image, matplotlib.
All geometry in EPSG:25830 (ETRS89 / UTM 30N).

## Rules for this refactor
- Characterize before changing: a golden-master test must pin a behaviour before it is refactored.
- A suspected bug gets a RED test for the correct behaviour, then a separate fix commit.
- Never change numbers reported in the thesis silently; record them in `docs/CHANGELOG.md`.
- Raw data lives outside the repo (`../data/raw`, `ENGINE_DATA_DIR`); never commit data or results.
- Code, docstrings and docs in English; conversation with the user in Spanish.

## Testing
- Run: `uv run pytest`
- Coverage: `uv run pytest --cov=src --cov-report=term-missing`
- Layout: `tests/unit`, `tests/integration`, `tests/fixtures` (small real extracts only).
- Real-data tests are marked `data` and skipped when `../data/raw` is missing.
- Catastro-derived Carabaña fixtures (parcel-level, golden masters) are not published: they live in
  `../data/fixtures-private/carabana`; tests that need them are marked `private` and skipped when missing.
  Committed Catastro fixtures (`tests/fixtures/raw`) are synthetic (`docs/LICENSING.md`).
- Never pipe pytest/ruff into `tail` before `git commit` without `set -o pipefail`.

## Build & Run
- Setup: `uv sync`
- Lint: `uv run ruff check .`
- Pipeline: `uv run engine --help` (package `src/engine`): `ingest` (stage 1), `model`, `evaluate`, `runs` (stage 2).
- End to end on real data: `ENGINE_E2E=1 uv run pytest tests/integration/test_stage2_end_to_end.py`.
- Legacy code was removed at the end of stage 2 (ADR-0001 exit criterion): read it with `git log -- legacy/`
  (last commit with it: e0a082a); its untracked result folders were moved to `../legacy_results/`.

## Conventions
- snake_case modules, PascalCase classes, `@dataclass` configs, Google-style docstrings, type hints.
- Use `logging`, not `print`; catch specific exceptions, never bare `except:`.
- Commits: Conventional Commits (`feat:`, `fix:`, `refactor:`, `test:`, `chore:`, `docs:`).
