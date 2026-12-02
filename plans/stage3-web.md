# Blueprint — Stage 3: public map of healthcare accessibility for public administrations

> Project: madrid-indicators (`Engine/`, GitHub `LucasMC2003/madrid-indicators`, branch `main`).
> Objective: a fast, accessible public web map of the Community of Madrid where municipal and regional
> health planners can see population distribution and healthcare accessibility by zone, open a fact sheet
> per zone and compare population models — built from the stage 2 outputs, served as static files.
> Author decisions (2026-12-02): audience = public administrations (municipal technicians, Consejería de
> Sanidad planners); MVP = public map + fact sheets, no accounts or payments; hosting = static frontend +
> PMTiles on Cloudflare R2; new own brand stored in a single `DESIGN.md` (user rule for projects without brand).
> Spec: thesis §7.2 (future work: web interface, API), ADRs 0001-0008, `docs/CHANGELOG.md`.
> Created 2026-12-02.

## Personas and key questions (drive every screen)
- **Municipal technician** (ayuntamiento): "Which neighbourhoods of my municipality have the worst access to
  hospitals, and how many people live there?" "How does my municipality compare with its neighbours?"
- **Regional planner** (Consejería de Sanidad): "Where would a new facility or more beds improve access the
  most?" "Which areas depend on hospitals in other municipalities?"
- **Analyst / researcher**: "How sensitive is the picture to the population model (dasymetric, K-means,
  SCHAC2)?" "Where does the data come from and what are its limits?"

## Invariants
- Python side as in stage 2 (TDD, ruff, pytest, contracts, CHANGELOG). Web side: TypeScript strict, ESLint,
  unit tests (Vitest), E2E (Playwright), each step committed with RED/GREEN evidence.
- **Publication policy (ADR-0009):** no parcel-level population is published. Sections publish the Censo
  2021 counts (already public). The grid publishes **banded classes** of modelled population density, never
  counts that could be differenced back to Censo or Catastro figures; cells with fewer than 10 modelled
  inhabitants or 3 dwellings are suppressed. KDE surfaces and K-means/SCHAC2 cluster nodes are methodological
  intermediates and are **not** published in the MVP (model comparison appears only as per-section statistics).
- **Method transparency (ADR-0008):** every map and fact sheet states that access is measured by straight-line
  distance (no road network, no travel times), with the catchment size, data dates (Censo 2021, CNH 2025,
  Catastro 2025-01) and the data version / run ids. Official Spanish terms (municipio, sección censal).
- The web reads only versioned public artifacts (`data/public/<version>/`): it never touches silver tables.
- Accessibility (WCAG 2.2 AA) and performance budgets are acceptance criteria, not polish.

## Steps

### T0a — SCHAC2 Madrid capital spike (lead, Python) — depends on nothing
Time and memory of the dasymetric + SCHAC2 run for Madrid capital (28079, ~136k parcels) and the largest
other municipalities; decide the SCHAC2 scope (all, or below a node limit) before any tile work depends on it.

### T0b — Region-wide run and data product spec (lead, Python) — depends T0a
Run stage 1 + 2 for all 179 municipalities (`engine ingest --all`, `engine model`, accessibility with the
territory demand rule). Measure time and memory per step; SCHAC2 on Madrid capital is unmeasured — if it
exceeds the budget (30 min), scope SCHAC2 to municipalities below a node limit and document it.
Write ADR-0009 (publication granularity, suppression threshold, attribution and licences of Catastro, INE,
Comunidad de Madrid, CNH) and `docs/DATA_PRODUCT.md` (layers, fields, units, version scheme).

### T1 — Export layer `engine export` (lead or sub-agent, Python) — depends T0
`src/engine/export/`: build public marts from silver tables — `sections` (population, 2SFCA, E2SFCA,
ranks, model comparison), `grid` (100 m or 250 m, ADR-0009), `municipalities` (summary + neighbours),
`facilities` (points, kind, capacity, ownership); suppression applied and tested. Write GeoJSON → PMTiles
with `tippecanoe` (build-time tool, ADR-0010) and per-municipality JSON fact sheets; a `manifest.json` with
version, sources, licences and checksums; JSON Schema of every artifact (`web/` generates TS types from it).
Tests: suppression and banding (no cell count can be recovered by differencing a section total),
schema validation, deterministic output, small fixture export used by web tests. Fact sheets read only these
per-municipality JSON files (never features back from tiles); the JSON Schemas are owned by Python.
Artifacts live in an immutable folder per data version (`data/public/<version>/`), so no cache invalidation.
Also exports the CSV tables behind the accessible table view.

### T2 — Design direction and system (sub-agent, design) — depends on nothing (parallel with T0-T1)
Per the user's routing rules: `ui-ux-pro-max:ui-ux-pro-max` for visual direction (public-sector data
product, trust, clarity, Spanish UI), `ui-ux-pro-max:design-system` for tokens → single `DESIGN.md` at the repo
root (colour, type, spacing, elevation, motion, cartographic palettes: sequential colour-blind-safe scale
for accessibility, diverging scale for model differences, classification rules with `mapclassify`
breaks), wireframes of the three screens (map, fact sheet, methodology) in `docs/design/`.
Exit: `DESIGN.md` reviewed against `ecc:frontend-design-direction` and WCAG contrast.

### T3 — Web scaffold (lead) — depends T1 (schemas), T2 (tokens)
`web/`: Next.js (static export) + TypeScript strict + Tailwind + shadcn/ui (`ui-ux-pro-max:ui-styling`),
MapLibre GL JS + `pmtiles` protocol, tokens from `DESIGN.md`, types generated from T1 JSON Schemas,
Vitest + Playwright, pnpm; app shell (header, layer control, legend slot, side panel), Spanish copy.
CI job builds the site against the fixture export. Library versions checked with Context7 docs.

### T4 — Map MVP (sub-agent, worktree) — depends T3
Layers: E2SFCA / 2SFCA accessibility by section and banded population density by grid; facilities with
capacity; legend with class breaks, units and text labels (colour-blind-safe cividis/viridis); hover tooltip;
keyboard-operable map controls with visible focus (WCAG 2.4.11); municipality search; URL state (layer, zoom,
selected zone) for sharing; permanent "straight-line distance" note and "datos a fecha de" stamp.
**Accessible equivalent:** a sortable table of municipalities and sections with the same indicators and CSV
download, reachable from the map and usable without it.

### T5 — Fact sheets (sub-agent, worktree) — depends T3 (parallel with T4; shares only the shell)
Panel for a section or municipality: indicators and their rank in the region, population, nearest
hospitals and their capacity, comparison of models (dasymetric vs K-means vs SCHAC2) with small charts,
plain-language explanation; printable view and PDF via the browser print stylesheet; CSV export. Usable
without the map. Data from the per-municipality JSON.

### T6 — Methodology, sources and licences page (sub-agent, worktree) — depends T3 (parallel with T4, T5)
What each indicator means, formulas (thesis §2.1.3, §4.4), catchment and decay parameters, known limits
(straight-line distance, Censo 2021 perturbation, diseminados, CNH coverage, suppression rules), CHANGELOG
summary, link to the thesis and the repository. **Licences and attribution** per source — Dirección General
del Catastro (reuse terms, attribution), INE (reuse with source cited), Comunidad de Madrid open data
(CC BY 4.0), Ministerio de Sanidad CNH (source and date), basemap/OSM if used (ODbL). Exit: each attribution
text checked against the publisher's current terms page (links recorded in `docs/DATA.md`).

### T7 — Quality gate (lead + review sub-agents) — depends T4-T6
`ecc:accessibility` audit (WCAG 2.2 AA: table equivalent, keyboard, focus, contrast, legends with text) with
axe in CI,
Lighthouse budget (LCP < 2.5 s on 4G, JS < 250 KB gz excluding map tiles), Playwright journeys for the
three personas, `ecc:react-reviewer` and `ecc:make-interfaces-feel-better` passes; fix CRITICAL/HIGH.

### T8 — Deploy and release (lead) — depends T7
Cloudflare Pages for the site, R2 bucket for `data/public/<version>/` (range requests, CORS, cache
headers), GitHub Actions (Python tests, export of the fixture, web build, E2E), documented release process
(`engine export --version 2026.12` → upload → bump site config). Deployment credentials are set by the
author; the agent never handles secrets.

## Dependency graph
```
T0a ─> T0b ─> T1 ─┐
T2 ────────────────┴─> T3 ─┬─> T4 ─┐
                  ├─> T5 ─┼─> T7 ─> T8
                  └─> T6 ─┘
```

## Execution decision (agents)
- **Parallel pair 1:** T0a-T1 (Python) ∥ T2 (design sub-agent): different domains, no shared files.
- **Serial:** T3 (scaffold, lead) fixes the shell, routing, data loading and tokens.
- **Parallel trio:** T4, T5, T6 as sub-agents in sibling worktrees on `stage3/<step>` branches; shared
  shell files are read-only for them; lead reviews and merges.
- **Review gates:** adversarial review of this plan (architect, strongest model) before T0; react and
  accessibility reviewers in T7.

## Out of scope
What-if scenarios (new facility or beds: need client-side 2SFCA or an API — stage 3b); accounts, payments,
API keys, server-side API (stage 3b); publishing KDE surfaces or cluster nodes; network travel times (r5py); recomputed thesis
tables (separate report); SCHAC2 thesis divergences (author decisions, CHANGELOG #11).

## Decision log
- 2026-12-02 — author product decisions (audience, MVP, hosting, brand) recorded above.
- 2026-12-02 — pre-review checklist (architect sub-agent, before the file existed) applied: disclosure rules
  (banded grid, suppression, no intermediates), straight-line distance disclosure, licences page with exit
  check, accessible table + CSV, fact sheets from JSON, T0 split with a SCHAC2 Madrid spike, what-if out of MVP,
  CSV/PDF export and data-date stamp in MVP. The stage 1 plan line "Stage 3: PostGIS, PMTiles, API, web" is
  superseded by this plan (static, no PostGIS/API in the MVP).
