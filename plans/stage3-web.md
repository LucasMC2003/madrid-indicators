# Blueprint — Stage 3: public map of healthcare accessibility for public administrations

> Project: madrid-indicators (`Engine/`, GitHub `LucasMC2003/madrid-indicators`, branch `main`).
> Objective: a fast, accessible public web map of the Community of Madrid where municipal and regional
> health planners see healthcare accessibility and estimated population by zone, open a printable fact sheet
> per municipality, section or basic health zone, and download the data — built from stage 2 outputs and
> served as static files. Spec: thesis §7.2, ADRs 0001-0010, `docs/CHANGELOG.md`, `docs/DATA.md`.
> Author decisions (2026-12-02): audience public administrations; MVP public map + fact sheets (no accounts,
> payments or API); static site + PMTiles on Cloudflare R2; new own brand in a single `DESIGN.md`.
> Reviewed by an architect sub-agent (strongest model) on 2026-12-02; findings applied (see decision log).

## Personas and key questions
- **Municipal technician:** which sections of my municipality have the worst access to hospitals and how many
  people live there; how does my municipality compare with its neighbours.
- **Regional planner (Consejería de Sanidad):** which basic health zones (ZBS) have the worst access; which
  areas depend on hospitals in other municipalities (`share_supply_outside_municipality`).
- **Analyst:** how sensitive the picture is to the population model; where the data comes from and its limits.
- Deferred to stage 3b: "where would a new facility or more beds help most?" (what-if, see T9).

## Invariants
- Python as in stage 2 (TDD, ruff, pytest, contracts, CHANGELOG). Web: TypeScript strict, ESLint, Vitest,
  Playwright, axe; each step committed with RED/GREEN evidence and pushed.
- **Publication (ADR-0009):** sections publish Censo 2021 counts (already public, "Fuente: INE"). The 250 m
  grid publishes only modelled population **rounded to 5 and banded**, labelled "población estimada (modelo)";
  cells with < 10 estimated inhabitants or < 3 dwellings are suppressed; a test proves a suppressed cell cannot
  be recovered by differencing its section total. Parcel-level values, KDE surfaces and K-means/SCHAC2 nodes
  are never published.
- **Method transparency (ADR-0008):** every map view and fact sheet says access is measured by straight-line
  distance (no road network), with catchment, data dates (Censo 2021, CNH 2025, Catastro 2025-01) and data
  version; border municipalities carry a note that hospitals outside the Community are not included.
- **Accessibility (WCAG 2.2 AA, RD 1112/2018):** everything on the map is also reachable through search + a
  sortable table and the fact sheets; legends show numeric ranges with text; boundaries and focus ≥ 3:1;
  zoom buttons (2.5.7); targets ≥ 24 px; reflow at 320 px; `aria-live` on selection; every chart has a data
  table; `lang="es"`; a "Declaración de accesibilidad" page.
- The web reads only the immutable public artifacts `data/public/<YYYYMMDD>-<run>/`; the site build pins one version.
- Official terminology from a glossary (municipio, sección censal, zona básica de salud) used in all UI text.

## Steps (verify commands run from `Engine/`; web commands from `Engine/web/`)

### T0a — Data product spec (lead) — no dependencies
ADR-0009 (publication), ADR-0010 (web stack, basemap) finalized; `docs/DATA_PRODUCT.md`: marts, fields, units,
glossary, version scheme, attribution texts. Ask the author before downloading the ZBS boundaries
(Comunidad de Madrid open data, CC BY 4.0). Exit: documents committed.

### T0b — Region-wide run (lead, Python) — depends T0a (can overlap T1a on fixtures)
Spike SCHAC2 + dasymetric on Madrid capital (28079) first; decide SCHAC2 scope (model nullable per municipality,
UI states when missing). Then stage 1 + 2 for all 179 municipalities. Verify: `uv run engine ingest --all`,
`uv run engine model --all`; timings and memory recorded in DATA_PRODUCT.md.

### T0c — Faster K-means and SCHAC2 up to Madrid capital (lead, Python) — depends T0b — DONE 2026-12-02
The Madrid spike (122,061 populated fine nodes) took 3,480 s and 3.8 GB for K-means and did not finish SCHAC2 in
1 h. Profile both, then speed them up (vectorised/sparse neighbour structures, mini-batch or warm-started K-means,
chunked distance work) until every municipality, 28079 included, runs. TDD: a golden-master test pins the current
results of the municipalities already computed before any change; results must stay identical unless a change is
justified and recorded in `docs/CHANGELOG.md`. Until T0c lands, `models_available` omits the skipped models and the
UI states it. Verify: `uv run engine model --muni 28079 --model kmeans --model schac2` with timings recorded in
DATA_PRODUCT.md.

### T1a — Public marts and disclosure control (lead, Python) — depends T0a
`src/engine/export/marts.py`: `sections` (Censo population, E2SFCA, 2SFCA, ranks, `share_supply_outside_municipality`,
per-model statistics), `zbs` (aggregates), `municipalities` (summary, neighbours), `grid_250m` (rounded, banded,
suppressed), `facilities` (hospitals: capacity, ownership, class). Class breaks (`mapclassify`, Fisher-Jenks) computed
here and written to the manifest. Verify: `uv run pytest tests/unit/export -q` (suppression, differencing test, rounding,
determinism of JSON/GeoJSON).

### T1b — Artifacts (lead or sub-agent, Python) — depends T1a
`engine export --version <YYYYMMDD>-<run>`: PMTiles via pinned `tippecanoe` (Docker in CI; GDAL PMTiles driver noted
as fallback), one JSON fact sheet per municipality, section-index JSON, CSV tables for download, `manifest.json`
(version, sources, attributions, licences, checksums, class breaks). JSON Schemas generated from pydantic models;
fixture export of 2 municipalities committed for web tests. Verify: `uv run engine export --muni 28035 --version test`.

### T2 — Design direction and system (sub-agent) — depends T0a
`ui-ux-pro-max:ui-ux-pro-max` (direction: public-sector data product, trust, clarity, Spanish),
`ui-ux-pro-max:design-system` → `DESIGN.md` (tokens, type, spacing, motion, cividis/viridis sequential palette,
legend and focus styles meeting the contrast rules), wireframes of map, fact sheet, table, methodology in
`docs/design/`. Exit: reviewed with `ecc:frontend-design-direction` and contrast checks.

### T3 — Web scaffold and frozen contracts (lead) — depends T1b (schemas + fixture), T2
ADR-0010 stack: Next.js static export, TypeScript strict, Tailwind with `DESIGN.md` tokens, shadcn/ui
(`ui-ux-pro-max:ui-styling`, every needed component pre-installed), MapLibre GL + `pmtiles` loaded client-only by
dynamic import, `generateStaticParams` to pre-render one fact-sheet page per municipality, pnpm, Vitest,
Playwright, axe. **Frozen for T4-T6:** routes, URL-state schema, selection store and side-panel slot contract,
data loader (manifest + version), generated TS types (`json-schema-to-typescript`, CI `git diff --exit-code`),
copy files `es/<feature>.json`, Playwright fixtures, shell with data-version stamp and attributions.
Verify: `pnpm build && pnpm test && pnpm exec playwright test`.

### T4 — Map (sub-agent, worktree `stage3/map`) — depends T3
E2SFCA by section (main layer), banded estimated population on the 250 m grid, ZBS outlines, hospitals with
capacity; legend with numeric ranges; tooltips; search by municipality/section/ZBS; URL state; zoom buttons;
straight-line note; basemap attribution. Verify as T3.

### T5 — Fact sheets and table (sub-agent, worktree `stage3/factsheets`) — depends T3
Pre-rendered fact sheet per municipality (and section/ZBS panels): indicators and ranks, population, nearest
hospitals and capacity, 2SFCA vs E2SFCA, model comparison with charts + data tables, print stylesheet (PDF), CSV
download; sortable table of municipalities/sections/ZBS with CSV export. Verify as T3.

### T6 — Methodology, sources, licences, accessibility statement (sub-agent, worktree `stage3/content`) — depends T3
Indicators and formulas (thesis §2.1.3, §4.4), parameters, limits (straight-line distance, Community border,
Censo perturbation, diseminados, CNH ≥ 10 beds, suppression), CHANGELOG summary, glossary, attributions — INE
("Fuente: INE"), Dirección General del Catastro (+ date), Comunidad de Madrid (CC BY 4.0), Ministerio de Sanidad CNH
(+ date, meaning not altered), basemap per ADR-0010 — each checked against the publisher's terms page;
"Declaración de accesibilidad". Verify as T3.

### T7 — Quality gate (lead + `ecc:react-reviewer`, `ecc:accessibility`) — depends T4-T6
Axe in CI with zero serious issues; Lighthouse CI: initial route ≤ 220 KB JS gz (150 KB tried; ADR-0010 amendment; map chunk lazy), LCP < 2.5 s on
4G; Playwright journeys for the three personas incl. keyboard-only; `ecc:make-interfaces-feel-better` pass;
fix CRITICAL/HIGH.

### T8 — Deploy and release (lead) — depends T7, T0b, T0c, Catastro licence clarified
Cloudflare Pages + R2 on a custom domain (not r2.dev), `Cache-Control: immutable, max-age=31536000` per version,
CORS and range requests; GitHub Actions (pytest, fixture export, schema/type diff, web build, E2E, axe, Lighthouse);
release runbook in `docs/RELEASE.md`. The author sets credentials; agents never handle secrets.

### T9 (stage 3b, not MVP) — What-if scenarios
Sparse sections × hospitals matrix within the catchment in the export; 2SFCA recomputed in a Web Worker when a user
adds beds or a facility.

## Dependency graph
```
T0a ─┬─> T1a ─> T1b ─┐
     ├─> T2 ─────────┴─> T3 ─┬─> T4 ─┐
     └─> T0b (region run) ───┼─> T5 ─┼─> T7 ─> T8
         └─> T0c (fast K-means/SCHAC2) ─────────────┘
                             └─> T6 ─┘
```

## Execution decision (agents)
- After T0a: **T1a-T1b (lead, Python) ∥ T2 (design sub-agent)** ∥ T0b (long run in the background).
- T3 serial (lead) freezes the shared contracts; then **T4, T5, T6 as three sub-agents in sibling worktrees**
  (`TFG/wt-<step>`), forbidden to touch the frozen files; lead reviews every diff and merges.
- Review gates: this plan (architect, done); T7 reviewers.

## Decision log
- 2026-12-02 — author product decisions (audience, MVP, hosting, brand).
- 2026-12-02 — architect review applied: numeric disclosure rules with a differencing test and 250 m grid; ZBS mart
  and layer; `share_supply_outside_municipality`; what-if moved to T9; table + search instead of keyboard tabbing
  through polygons; WCAG 2.2 checklist and accessibility statement; basemap and attributions; T0 and T1 split;
  frozen contracts for T3; pre-rendered fact sheets; JS budget 150 KB initial; immutable version folders
  `<YYYYMMDD>-<run>`; E2SFCA main layer, model comparison only in fact sheets; one grid size.
- 2026-12-02 — ADRs 0009 and 0010 accepted by the author; execution handed to a fresh session.
- 2026-12-02 — T0a: `docs/DATA_PRODUCT.md`. Author approved downloading the ZBS boundaries (only open polygon
  source: the COVID-19 TIA dataset, 286 zones, zonification 2019) and the Protomaps basemap extract, and installing
  tippecanoe, pmtiles and pnpm with Homebrew (no Docker locally). Indicators published per 1,000 inhabitants; demand
  = `dasymetric_landuse` fine nodes region-wide; grid complementary suppression per section and municipality.
- 2026-12-02 — T0b spike on Madrid capital (28079, 122,061 populated fine nodes): dasymetric_landuse 1.7 s,
  dasymetric_dwellings 7.3 s, centroid 2.2 s, weighted_centroid 3.4 s; K-means 3,480 s / 3.8 GB; SCHAC2 not finished
  in 1 h. Decision: `engine model --all --max-nodes 20000` skips the aggregated models above the threshold (only 28079;
  next largest 28065 with 14,304 nodes), the manifest records the skip and `models_available` omits them.
  Fast models region-wide: 48.5 s, 1.34 GB peak.
- 2026-12-02 — author decisions relayed by the lead session:
  1. **Catastro licence: verify, do not publish yet.** The Catastro terms of the downloaded bulk files are checked and,
     if needed, an authorisation request is drafted for the author to send. Development continues, but nothing is
     published or deployed publicly until this is clarified (T8 stops before deploy).
  2. **K-means/SCHAC2 on Madrid: optimise before publishing.** New step T0c; it blocks the public release.
  3. **Initial JS budget: try 150 KB gz, accept 220 KB.** If T7 cannot reach 150 KB, the official limit becomes
     220 KB gz, recorded here and in ADR-0010.
  4. **Protomaps glyphs/fonts: download approved** (URL and size stated in the report before downloading).
  5. **Product name: "Alcance".**
  6. **Accessibility statement:** the responsible party is the author, Lucas Monzón Castaño (personal project, author
     of the thesis); the contact email stays a placeholder until he confirms it.
- 2026-12-02 — T7 JS budget: 150 KB not reachable (framework ~132 KB gz); after splitting copy per namespace and
  lazy panels: content 139, fact sheets 141, table 168, map 180 KB gz. Official limit 220 KB gz, `pnpm budget:js`
  (ADR-0010 amendment). Region data version `20261202-695578a26ee9` exported locally (not published).
- 2026-12-02 — T7 review outcome. Fixed (TDD, commits 44c698a, 9aa3512, db34b50): React HIGH 1-2 (error boundaries,
  map error hidden by a later ready), MEDIUM 4 (manifest retry) and 6 (stale selection); accessibility SERIOUS 1
  (hospitals only reachable with a pointer: **contract change**, `SearchEntry.kind` gains `hospital`, fixture
  `fixture-28035-28007-v4`, tables identical to v3), SERIOUS 2 (clipped canvas focus ring), MODERATE 3 (focus on
  Cerrar), 5 (pager focus), 7 (Escape closes the tooltip), 9 (empty `<dt>`). Lighthouse on the region build:
  accessibility, best practices and SEO 100 on map, Madrid sheet, table, methodology; map LCP 1.58 s and sheet
  LCP 1.60 s (Slow 4G, 4x CPU), CLS 0 (table CLS 0.173 fixed). **Known, not fixed** (to list in the
  accessibility statement or a follow-up): React MEDIUM 3 (one transient tile error covers the map), 5
  (`useInitialSearch` module global under StrictMode), 7 (filtering on every keystroke), 8 (desktop hydration
  flash), LOW 9-13; accessibility MODERATE 4 (no visible cue on mobile after a selection), 6 (sticky first table
  column can cover focus when scrolling horizontally), 8 (no pan buttons; the keyboard pans the focused canvas),
  MINOR 10-15. The `make-interfaces-feel-better` polish pass was not run.
- 2026-12-02 — T8 prepared, not deployed: `.github/workflows/ci.yml` (engine ruff + pytest incl. fixture schema
  drift, web lint/types/unit/build, generated-type drift, `budget:js`, Playwright + axe, Lighthouse CI) and the
  runbook `docs/RELEASE.md` (Pages + R2 custom domain, immutable cache, CORS for ranges, `_headers` with
  `worker-src blob:`, pre-release checklist). Deviation from ADR-0010: CI does not run tippecanoe (no fixture
  re-export in CI); it checks the committed fixture against the pydantic contracts instead. Release blocked on
  the Catastro access date, T0c, the accessibility contact email and the author's Cloudflare credentials.
- 2026-12-02 — T0c done (commit 0516994; author approval relayed by the lead session). Profiling: K-means spent
  89 % of its time in the weighted silhouette, which rebuilt the O(n²) distances once per k. Fix: one shared
  distance pass, bit-identical. Madrid K-means went from 3,480 s / 3.8 GB to 90 s / 1.8 GB. SCHAC2 already ran
  on Madrid in 73 s / 2.2 GB and was left unchanged. The spike's "SCHAC2 not finished" was K-means using up
  the hour; its runs had already written Madrid, so the earlier export carried those scores.
  Golden master of 178 municipalities written by the pre-T0c code; all reproduce. Budget: 300 s and 3 GB
  per model on Madrid (`test_madrid_budget.py`, ENGINE_E2E=1). No method decision was needed: no
  approximation, no sampling.
  T0b rerun for 28079: models in 131 s. Re-export to `20261202-695578a26ee9-2` (new `-<n>` suffix for a
  same-day re-export): tables and sheets identical to the previous version; the search index adds hospitals.
- 2026-12-03 — Author decisions relayed by the lead session: (1) accessibility contact email = the repository's
  address (done, 13d8319); (2) Catastro access date still to be confirmed by the author (not filled); (3) Cloudflare
  deployment paused: for now a personal, non-commercial app; T8 stays as prepared (CI + runbook), no further steps.
- 2026-12-03 — CI review. Run #1 (d47c671) and the 17cd6ff run were cancelled by the next push
  (`cancel-in-progress`). Runs #2-#4 (44c698a, 9aa3512, db34b50) failed in typecheck (`LayoutProps`/`PageProps` from
  `.next/types`, missing in a clean checkout) and pytest (Rich styles the CLI help when `GITHUB_ACTIONS` is set);
  both were fixed in a368484. Runs #5-#7 (a368484, 0516994, 6532460) passed web and engine. They failed Lighthouse
  CLS 0.36 on `/datos/`: the fixture's 2-row table pulled the footer into the reserved screen of height. Fixed in
  3ffcc57: the loaded table keeps the reserved height. The E2E guard now covers the default level, < 0.01.
  First green run: 47131654328 (13d8319), with engine, web and lighthouse all passing.
- 2026-12-03 — Author decision: "por el momento así está bien tan solo en local". The site stays local only; T8 is
  frozen as prepared. Local use is documented in `web/README.md`: export, build with `DATA_DIR`, `DATA_VERSION`
  and `BASEMAP_FILE`, then `pnpm serve`. Verified on version `20261202-695578a26ee9-2`: the map is ready with the
  basemap and labels, a Madrid hospital is selected, and the Madrid fact sheet lists all six models.
