# Web contracts (stage 3, T3)

The files below are **frozen** for the parallel steps T4 (map), T5 (fact sheets, panels, table) and
T6 (content). A step that needs a change in a frozen file asks the lead; the lead reviews every diff with
`git diff --name-only main...stage3/<step>` against this list before merging.

## Frozen
- Tooling: `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `next.config.ts`, `tsconfig.json`,
  `eslint.config.mjs`, `vitest.config.ts`, `vitest.setup.ts`, `vitest.server-only.ts`, `playwright.config.ts`,
  `components.json`, `data-version.json`, `scripts/**`, `fixtures/**`.
- Routes and shell: `src/app/**` (routes, layout, `globals.css`, fonts, 404), `src/components/shell/**`,
  `src/components/ui/**` (shadcn components, pre-installed).
- Data and state: `src/lib/**` (config, data loaders, URL state, formatting, classes, CSV, tokens),
  `src/types/generated/**` (from the engine JSON Schemas: `pnpm gen:types`, CI fails on a diff),
  `src/features/selection/**` (selection store, URL sync, side-panel slot).
- Copy: `src/copy/index.ts`, `src/copy/es/common.json` (glossary terms, shared states).
- E2E: `e2e/fixtures.ts` (`expectAccessible`, fixture ids), `e2e/shell.spec.ts`.
- Outside `web/`: the Python engine, `DESIGN.md`, `docs/DATA_PRODUCT.md`.

## Owned (each step edits only its own files)
| Step | Files |
|---|---|
| T4 map | `src/features/map/**`, `src/copy/es/map.json`, `e2e/map*.spec.ts` |
| T5 fact sheets, panels, table | `src/features/factsheet/**`, `src/features/panels/**`, `src/features/table/**`, `src/copy/es/factsheet.json`, `src/copy/es/table.json`, `e2e/factsheet*.spec.ts`, `e2e/table*.spec.ts` |
| T6 content | `src/features/content/**`, `src/copy/es/content.json`, `e2e/content*.spec.ts` |

## Interfaces
- **Routes** (`trailingSlash`): `/` map (`MapPage` from `@/features/map/MapPage`), `/municipio/<cmun>/`
  (`FactSheetView({ sheet, manifest })`), `/datos/` (`DataTableView({ manifest })`), `/metodologia/`
  (`MethodologyPage({ manifest })`), `/accesibilidad/` (`AccessibilityStatement()`). Entry components keep
  these names and props.
- **URL state** (`src/lib/url-state.ts`): map `?capa=e2sfca|two_sfca|poblacion&zbs=1&sel=<kind>:<id>&z&lat&lon`;
  table `?nivel=municipios|secciones|zbs&orden=<col>&dir=asc|desc`. Use the parse/serialize functions only.
- **Selection** (`src/features/selection`): `useSelection()` store `{ selection, source, select(sel, source), clear() }`;
  `<SelectionUrlSync />` mirrors it to `sel`; `<SelectionPanel />` is the side-panel slot: it announces the
  selection (`aria-live`) and renders `panels[kind]` from `@/features/panels/registry` (T5) with `PanelProps { id }`.
  The map page (T4) decides where the slot lives (docked panel / bottom sheet).
- **Data**: build time `@/lib/data/server` (`getManifest`, `listMunicipalities`, `getFactSheet`, `getSearchIndex`);
  client `@/lib/data/client` (`fetchManifest`, `fetchSearchIndex`, `fetchFactSheet`, `fetchTable`, `tableUrl`,
  `useData`, `useSearchLabels`); URLs via `dataUrl()` from `@/lib/config`. Tiles: `dataUrl("tiles/indicators.pmtiles")`,
  layers and properties in `manifest.layers`; basemap `BASEMAP_URL` ("" when absent: render without basemap).
- **Display**: numbers through `@/lib/format`; classes and legend labels through `@/lib/classes`
  (`manifest.class_breaks.<field>`, k may be < 5); colours through `@/lib/tokens` (never raw hex in features).
- **Accessibility**: every E2E state calls `expectAccessible(page)`; WCAG 2.2 AA rules in DESIGN.md §10.

## Commands (from `web/`)
`pnpm build` (syncs the pinned data version into `public/data/`, static export to `out/`), `pnpm test`
(Vitest), `pnpm test:e2e` (Playwright on `out/`, local Google Chrome), `pnpm lint`, `pnpm typecheck`,
`pnpm gen:types`. Real data: `DATA_DIR=../../data/public DATA_VERSION=<version> BASEMAP_FILE=<pmtiles> pnpm build`.
