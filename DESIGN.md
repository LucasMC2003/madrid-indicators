# DESIGN.md — single source of brand truth (stage 3 web)

Scope: public web map, fact sheets, tables and content pages of madrid-indicators (`plans/stage3-web.md`, T2).
Every web token, colour, font and motion value comes from this file; components never use raw hex.
Change a value here first, re-run `uv run python docs/design/contrast_check.py`, then update the web theme.
Wireframes: `docs/design/`. Data terms: glossary in `docs/DATA_PRODUCT.md`.

## 1. Identity

**Name (proposal for the author — not decided):** **Alcance** — *Accesibilidad hospitalaria en la Comunidad de Madrid*.
"Alcance" evokes reach and catchment (área de influencia) without sounding like an institution.
Alternatives: *Cercanía*, *Atlas de acceso hospitalario*. Wordmark is text only (no logo, no emblem).

- Own brand. Never use institutional logos, the Comunidad de Madrid red/stars, the Gobierno de España
  colours or coat of arms, the SERMAS identity, or a red cross (protected emblem). Sources are credited in
  text attributions only.
- Direction (UI UX Pro Max: "Minimalism & Swiss Style", variance 2, motion 2, density 7): sober, grid-based,
  data-first. Colour is reserved for data; chrome is neutral ink + one petrol accent. No gradients, no
  decorative imagery, no emoji, icons from Lucide (stroke 1.75 px, 20 px, `aria-hidden` when decorative).
- Signature detail: the **two-stroke line** (ink core on a white casing, §7.3) used for every boundary,
  outline and marker, and the **class chip** ("■ clase 2 de 5") that follows every coloured value from map
  to panel, table, fact sheet and print. Both carry meaning, so they double as accessibility features.
- Voice: Spanish (`lang="es"`), plain and precise, impersonal ("Se muestra…"), official glossary terms
  (municipio, sección censal, zona básica de salud (ZBS), población estimada (modelo), distancia en línea recta).
- Numbers: `Intl.NumberFormat('es-ES', { useGrouping: 'always' })` → `1.000`, `2,35` (CLDR does not group
  4-digit numbers by default). Ranges with en dash and spaces: `1,20 – 2,35`. Units always written out once
  per view: "camas ponderadas por 1.000 habitantes".

## 2. Colour tokens (light theme, required)

Primitive → semantic, shadcn/ui variable names. Hex is canonical (contrast table in §11).

```css
:root {
  /* primitives */
  --ink-950: #0B1F2A;   --ink-800: #24343D;   --ink-600: #4A5862;   --ink-500: #6B7880;
  --ink-200: #D5DCDF;   --ink-100: #EDF0F1;   --ink-50:  #F7F8F8;   --white:   #FFFFFF;
  --petrol-800: #0A4659; --petrol-700: #0E5A72; --petrol-50: #E3EEF2;
  --red-700: #B42318;   --red-50: #FDECEA;    --amber-800: #7A4D00; --amber-50: #FFF3D6;
  --green-700: #1E6B3A;

  /* semantic (shadcn/ui names) */
  --background: var(--ink-50);          --foreground: var(--ink-950);
  --card: var(--white);                 --card-foreground: var(--ink-950);
  --popover: var(--white);              --popover-foreground: var(--ink-950);
  --primary: var(--petrol-700);         --primary-foreground: var(--white);
  --primary-hover: var(--petrol-800);
  --secondary: var(--ink-100);          --secondary-foreground: var(--ink-950);
  --muted: var(--ink-100);              --muted-foreground: var(--ink-600);
  --accent: var(--petrol-50);           --accent-foreground: var(--ink-950);   /* selected row, active tab */
  --destructive: var(--red-700);        --destructive-soft: var(--red-50);
  --warning-foreground: var(--amber-800); --warning: var(--amber-50);        /* method / border notes */
  --success: var(--green-700);
  --border: var(--ink-200);             /* decorative dividers only (not required for understanding) */
  --input: var(--ink-500);              /* control boundaries, ≥ 3:1 */
  --ring: var(--petrol-700);
  --radius: 0.375rem;

  /* map */
  --map-ink: var(--ink-950);  --map-casing: var(--white);
  --map-land: #F2F1EE;  --map-water: #C9D6DD;  --map-park: #E3E9DF;  --map-road: #FFFFFF;
  --map-label: var(--ink-800);  --map-label-halo: var(--white);
  --map-nodata-bg: #ECEEEF;  --map-nodata-line: var(--ink-500);
  --seq-1: #FEE838; --seq-2: #BCAE6C; --seq-3: #7D7C78; --seq-4: #434E6C; --seq-5: #00224E;
  --pop-1: #FDE725; --pop-2: #7AD151; --pop-3: #22A884; --pop-4: #2A788E; --pop-5: #414487; --pop-6: #440154;
}

/* dark theme (optional, chrome only — the map keeps the light basemap so palettes read the same) */
.dark {
  --background: #0C161C;  --foreground: #E8EEF0;  --card: #13212A;  --card-foreground: #E8EEF0;
  --popover: #13212A;     --muted: #1B2B35;       --muted-foreground: #A9B6BD;
  --primary: #6CC0D9;     --primary-foreground: #0B1F2A;  --accent: #173543;
  --border: #23343F;      --input: #7E8E97;       --ring: #6CC0D9;
}
```

Tailwind v4 (`app/globals.css`, after `@import "tailwindcss";`):

```css
@theme inline {
  --color-background: var(--background);   --color-foreground: var(--foreground);
  --color-card: var(--card);               --color-card-foreground: var(--card-foreground);
  --color-popover: var(--popover);         --color-popover-foreground: var(--popover-foreground);
  --color-primary: var(--primary);         --color-primary-foreground: var(--primary-foreground);
  --color-primary-hover: var(--primary-hover);
  --color-secondary: var(--secondary);     --color-secondary-foreground: var(--secondary-foreground);
  --color-muted: var(--muted);             --color-muted-foreground: var(--muted-foreground);
  --color-accent: var(--accent);           --color-accent-foreground: var(--accent-foreground);
  --color-destructive: var(--destructive); --color-warning: var(--warning);
  --color-warning-foreground: var(--warning-foreground);
  --color-border: var(--border);           --color-input: var(--input);   --color-ring: var(--ring);
  --color-seq-1: var(--seq-1); --color-seq-2: var(--seq-2); --color-seq-3: var(--seq-3);
  --color-seq-4: var(--seq-4); --color-seq-5: var(--seq-5);
  --font-sans: var(--font-atkinson), system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-mono: var(--font-atkinson-mono), ui-monospace, "SF Mono", Menlo, monospace;
  --radius-sm: 0.25rem; --radius-md: 0.375rem; --radius-lg: 0.5rem;
  --ease-out: cubic-bezier(0.2, 0, 0, 1); --ease-in: cubic-bezier(0.4, 0, 1, 1);
  --breakpoint-sm: 40rem; --breakpoint-md: 48rem; --breakpoint-lg: 64rem; --breakpoint-xl: 80rem;
}
```

MapLibre cannot read CSS variables: `web/src/map/tokens.ts` exports the same hex values (one module,
unit test compares it to this file's §2 block).

## 3. Typography

- **Atkinson Hyperlegible Next** (SIL OFL 1.1, variable 200–800, Latin Extended incl. ñ, á, ü, «») for all UI;
  designed for low-vision legibility (distinct I/l/1, 0/O). **Atkinson Hyperlegible Mono** (OFL) for codes
  (`2807901001`, `E446000N4474250`) and numeric table columns.
- Load with `next/font/google` (`Atkinson_Hyperlegible_Next`, `Atkinson_Hyperlegible_Mono`, `subsets: ['latin',
  'latin-ext']`, `display: 'swap'`, variables `--font-atkinson`, `--font-atkinson-mono`): self-hosted at build,
  no request to Google at runtime. Fallback stack in `@theme`; `adjustFontFallback` on to limit CLS.
- Numbers: `font-variant-numeric: tabular-nums` on every figure in tables, legends, KPIs. T3 verifies the
  `tnum` feature in the shipped file; if missing, numeric cells use the mono family.
- Weights: 400 body, 600 labels/headings, 700 KPI numbers only. No italics for data; no all-caps body text
  (small caps labels allowed with `letter-spacing: 0.04em`, ≤ 3 words).

| Token | Size / line height | Use |
|---|---|---|
| `text-xs` | 12 / 16 px | map attribution, footnote markers only (never body) |
| `text-sm` | 14 / 20 px | table cells, legend labels, tooltips, captions |
| `text-base` | 16 / 24 px | body, side panel, form controls (≥ 16 px avoids iOS zoom) |
| `text-lg` | 18 / 28 px | panel titles, section leads |
| `text-xl` | 20 / 28 px | h3 |
| `text-2xl` | 24 / 32 px | h2, fact-sheet section heads |
| `text-3xl` | 30 / 36 px | h1 (page title, municipio name) |
| `text-kpi` | 36 / 40 px, 700, tabular | KPI value in fact sheet |

Measure: prose ≤ 72 ch (`max-w-prose`); headings `text-wrap: balance`, paragraphs `text-wrap: pretty`.

## 4. Spacing, radii, shadows, layout

- Spacing: 4 px grid (Tailwind default): 4, 8, 12, 16, 20, 24, 32, 40, 48, 64. Panel padding 16 (mobile) /
  24 (≥ md); gap between controls 8; between sections 32.
- Radii: `sm` 4 px (chips, swatches 0), `md` 6 px (buttons, inputs, cards), `lg` 8 px (sheets, dialogs).
  Nested radius = outer − padding. Pills only for the version stamp.
- Shadows (cool ink, low): `--shadow-sm: 0 1px 2px rgb(11 31 42 / .10), 0 0 0 1px rgb(11 31 42 / .06)` for
  floating map controls; `--shadow-md: 0 4px 12px rgb(11 31 42 / .12), 0 0 0 1px rgb(11 31 42 / .06)` for
  popovers and the mobile bottom sheet. Cards on the page use a 1 px `--border`, no shadow.
- Breakpoints: base (320–639), `sm` 640, `md` 768, `lg` 1024 (side panel docks), `xl` 1280. No horizontal
  scroll at 320 px except inside data tables (own scroll container with a visible "Desliza →" hint).
- Targets: every interactive element ≥ 24 × 24 px (2.5.8); map controls and primary buttons 40 px, 44 px under
  `@media (pointer: coarse)`. Spacing between adjacent targets ≥ 8 px.

## 5. Motion

| Token | Value | Use |
|---|---|---|
| `--dur-1` | 120 ms, `ease-out` | hover/press colour, focus ring appear |
| `--dur-2` | 180 ms, `ease-out` (exit 140 ms `ease-in`) | popover, tooltip, tab indicator |
| `--dur-3` | 240 ms, `ease-out` (exit 200 ms) | side panel, mobile bottom sheet (transform only) |
| map | `flyTo` 600 ms, `easeTo` 300 ms | search result → zoom to feature |

- Animate `opacity`/`transform` only, never layout properties. No scroll reveals, no count-up numbers.
- Transitions list their properties (`transition-property: background-color, border-color, color,
  box-shadow` or `opacity, transform`); never `transition: all`, never `will-change: all`. Interruptible
  state changes use CSS transitions, not keyframes. Press feedback: `active` = `primary-hover` bg, no scale.
- `@media (prefers-reduced-motion: reduce)`: all durations 0 ms; map uses `jumpTo`; MapLibre
  `fadeDuration: 0`. Respect the OS setting, no in-app override needed.

## 6. Focus, states, controls

- Focus ring: `outline: 2px solid var(--ring); outline-offset: 2px` on `:focus-visible` for every control;
  over the map canvas and coloured fills add `box-shadow: 0 0 0 4px var(--white)` behind it so the ring always
  sits on white (≥ 3:1). Never `outline: none` without a replacement. Focused element never hidden by the
  sticky header or bottom sheet (2.4.11: `scroll-padding-top` = header height).
- Buttons: primary = `primary` bg / white text, hover `primary-hover`; secondary = card bg, 1 px `input`
  border, ink text, hover `muted` bg; ghost = transparent, hover `muted`. Disabled: `muted` bg,
  `muted-foreground` text, `aria-disabled`, no opacity-only state.
- Selected (tabs, layer switcher, table row): `accent` bg + 3 px `primary` left/bottom indicator + text weight
  600 — never colour alone. `aria-selected`/`aria-pressed`/`aria-current` set accordingly.
- Links: `primary`, underline always in prose (offset 2 px), hover `primary-hover`.
- Small icon controls (attribution "i", sheet close) keep a 24 px visual box but extend the hit area to
  40 px with a `::before` pseudo-element where neighbours allow; hit areas never overlap.
- Root: `-webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale`.

### Content states (every data view)
| State | Trigger | Feedback | Next action |
|---|---|---|---|
| Loading | manifest / tiles / sheet JSON pending | panel skeleton with fixed heights (no CLS); map shows basemap + "Cargando datos…" (`aria-busy`) | none; cancel by navigating |
| Empty | nothing selected; search with no results | "Selecciona una zona en el mapa o búscala." / "No hay resultados para «x». Prueba con el código INE." | search, "Ver como tabla" |
| Partial | section without data, model not run (`models.*` null), suppressed grid cells, border municipio | hatch + "Sin datos" / "No calculado" / omitted cells explained in the legend / warning note | Metodología › Límites |
| Error | manifest or PMTiles fetch fails, WebGL unavailable | inline `destructive` alert: "No se ha podido cargar el mapa." + cause in plain words | "Reintentar"; "Ver como tabla" and fichas (static, work without WebGL) |
| Success | CSV download, link copied | inline confirmation "Enlace copiado" (`role="status"`, 4 s) | — |
| Permission | n/a: public site, no accounts (ADR-0010) | — | — |

## 7. Map

### 7.1 Indicator choropleth — cividis, 5 classes (E2SFCA main layer, 2SFCA optional)
Fisher-Jenks breaks from `manifest.json` (`class_breaks.<field>`). Darker = more access ("más camas
ponderadas por 1.000 habitantes"). Cividis is designed for colour-vision deficiency (monotonic lightness,
blue-yellow only); adjacent classes differ by ≥ 1.79:1 in luminance (§11), so the order also reads in greyscale.

| Class | Token | Hex | Legend label (example) |
|---|---|---|---|
| 1 (menor acceso) | `--seq-1` | `#FEE838` | `0,00 – 0,85` |
| 2 | `--seq-2` | `#BCAE6C` | `0,85 – 1,40` |
| 3 | `--seq-3` | `#7D7C78` | `1,40 – 2,10` |
| 4 | `--seq-4` | `#434E6C` | `2,10 – 3,05` |
| 5 (mayor acceso) | `--seq-5` | `#00224E` | `3,05 – 6,90` |
| sin datos | hatch | `#ECEEEF` + `#6B7880` | `Sin datos` |

Fill opacity 1 (contrast is measured at full opacity); basemap roads (white, 0.5 px, 40 %) and labels are
drawn **above** the fill. Layer order: land/water → choropleth → roads → boundaries → hospitals → labels.

### 7.2 Población estimada (modelo) — viridis, 6 bands (250 m grid, exclusive with 7.1)
Bands from the mart, not breaks: `10–49` `#FDE725`, `50–99` `#7AD151`, `100–249` `#22A884`, `250–499`
`#2A788E`, `500–999` `#414487`, `1000+` `#440154`. Legend title always "Población estimada (modelo)"
with note "Valores redondeados a 5. No se publican celdas con menos de 10 habitantes estimados." Suppressed
cells are omitted from the tiles: they show the basemap; no hatch (a hatch would reveal them).
Only one fill layer is visible at a time (layer switcher is a radio group) so the two palettes never mix.

### 7.3 Boundaries, hospitals, interaction states
Every line and marker is a **two-stroke** symbol: ink core over a white casing, so one of the two strokes
is ≥ 3:1 against any fill or basemap colour (worst case 4.18:1 on `--seq-3`).

| Feature | Core | Casing (drawn below) | Zoom |
|---|---|---|---|
| municipio | 2 px `--map-ink` solid | 4 px white | always |
| zona básica de salud | 1.5 px `--map-ink`, dash 4-3 | 3.5 px white | toggle, default off |
| sección censal | 0.75 px `--map-ink` (opacity 1) | 2 px white (opacity 1) | ≥ 11 |
| hover | 2 px ink | 4 px white | — |
| selected | 3 px ink + 1 px inner white | 6 px white | — |

- Hospitals: 24 px rounded square (radius 4), `--map-ink` fill, white "H" glyph (600, 14 px), 2 px white
  border; size by beds 24 / 30 / 36 px (`< 200`, `200–499`, `≥ 500 camas`), size legend with the three
  ranges as text. Hospitals without CNH capacity: outline-only square (white fill, ink border) labelled
  "Sin camas en el CNH (no entra en el indicador)". No red, no cross.
- Selected state is announced (`aria-live="polite"`: "Seleccionada: sección 2807901001, Madrid. Accesibilidad
  2,35 …") and mirrored in the side panel and URL; hover shows a tooltip (name + value + class) and is never
  the only way to get a value.
- No-data hatch: SVG pattern 8 × 8 px, 1.5 px `#6B7880` diagonal (45°) on `#ECEEEF` (3.90:1).

### 7.4 Legend layout
Card in the bottom-left (desktop) / in the bottom sheet "Leyenda" tab (mobile), width 240 px.
```
Accesibilidad hospitalaria (E2SFCA)          ← text-sm 600
camas ponderadas por 1.000 habitantes         ← text-sm, muted-foreground
[■] 0,00 – 0,85   menor acceso                ← swatch 24×16, 1 px --input outline, radius 0
[■] 0,85 – 1,40
[■] 1,40 – 2,10
[■] 2,10 – 3,05
[■] 3,05 – 6,90   mayor acceso
[▨] Sin datos
Cortes: Fisher-Jenks, 5 clases · Distancia en línea recta, 3,6 km
```
The legend is HTML (not drawn in the canvas), a `<ul>` with each range as text; the same ranges appear
as a column in the table view. Swatches carry a 1 px `--input` outline so the light yellow is visible on white.

## 8. Fixed content on every map view and fact sheet
- Method note (`warning` bg, info icon): "Accesibilidad medida en distancia en línea recta (sin red viaria),
  área de influencia de 3,6 km. No incluye hospitales fuera de la Comunidad de Madrid." Border municipalities
  (`community_border`) add: "Municipio próximo al límite: puede infravalorarse el acceso."
- Data-version stamp (pill, mono, `muted`): `Datos 20261202-3fa9c41b07de` linking to Metodología › Versiones,
  plus dates "Censo 2021 · CNH 2025 · Catastro 2025-01".
- Attributions: exact texts from `docs/DATA_PRODUCT.md` (MapLibre attribution control, expanded by default
  on desktop, compact "i" button 24 px on mobile).

## 9. Print (fact sheet → PDF)
- `@page { size: A4; margin: 15mm 14mm 18mm; }`; body 10.5 pt / 1.4, h1 18 pt, h2 13 pt, tables 9 pt
  tabular; ink on white only (`--background` → white, shadows/radii removed).
- Hide: header nav, search, buttons, layer switcher, interactive map. Show instead the static locator map
  (pre-rendered SVG of the municipio over its neighbours, cividis classes + hatch) and all chart data tables.
- `break-inside: avoid` on KPI blocks, tables and figures; repeat table headers (`thead {display:
  table-header-group}`); links print their URL in a footnote list, not inline.
- Footer on every page (`position: fixed` print footer): version stamp, generated date, page URL, method note
  short form "Distancia en línea recta · 3,6 km", attributions. Colour swatches keep
  `print-color-adjust: exact`; every coloured value also prints its class number ("clase 2 de 5").

## 10. Accessibility rules the tokens must satisfy (WCAG 2.2 AA, RD 1112/2018)
1. Text ≥ 4.5:1 (≥ 3:1 only for ≥ 24 px or ≥ 18.66 px bold); no text over the choropleth except basemap
   labels with a 2 px white halo.
2. Non-text ≥ 3:1: control borders (`--input`), focus ring, selected indicators, legend swatch outlines,
   boundaries and markers (two-stroke rule §7.3), no-data hatch.
3. Colour never alone: classes have text ranges; selection has outline + panel + live text; table has the
   class number column.
4. Targets ≥ 24 px; zoom +/− buttons (2.5.7 dragging alternative); keyboard pan with arrow keys on the
   focused map; "Saltar al contenido" and "Ver como tabla" skip links.
5. Reflow at 320 px CSS (400 % zoom): single column, bottom sheet, no clipped controls; text spacing
   overrides (1.4.12) must not clip — no fixed heights on text containers.
6. `prefers-reduced-motion` honoured (§5); `prefers-contrast: more` swaps `--border` to `--input`.

## 11. Measured contrast (script: `docs/design/contrast_check.py`, 2026-12-02, 0 failures)

| Pair | Ratio | Need |
|---|---:|---:|
| `foreground` on `background` / `card` / `muted` | 15.87 / 16.89 / 14.74 | 4.5 |
| `muted-foreground` on `background` / `card` / `muted` | 6.89 / 7.33 / **6.40** | 4.5 |
| `primary` (link) on `background` / `card` / `accent` | 7.25 / 7.71 / 6.53 | 4.5 |
| white on `primary` / `primary-hover` | 7.71 / 10.33 | 4.5 |
| `destructive` on `card` / on `destructive-soft` | 6.57 / 5.75 | 4.5 |
| `warning-foreground` on `warning` (method note) | 6.59 | 4.5 |
| `success` on `card` | 6.52 | 4.5 |
| `foreground` on `--map-land` | 14.95 | 4.5 |
| dark: fg on bg / card; muted-fg on bg / card; primary on bg / card | 15.62 / 14.01; 8.82 / 7.91; 8.87 / 7.96 | 4.5 |
| `input` border vs `card` / `background` / `--map-land` | 4.54 / **4.27** / 4.02 | 3 |
| `ring` vs `card` / `background` / `muted` / `accent` | 7.71 / 7.25 / 6.73 / 6.53 | 3 |
| dark: `input` vs card; `ring` vs bg / card | 4.85; 8.87 / 7.96 | 3 |
| no-data hatch line vs hatch bg | **3.90** | 3 |
| boundaries / hover / selected / hospital (best of ink or white) — worst fill `--seq-3` | **4.18** | 3 |
| cividis classes 1–5 vs best stroke | 13.52 / 7.57 / 4.18 / 8.25 / 15.69 | 3 |
| viridis bands 1–6 vs best stroke | 13.37 / 8.90 / 5.63 / 5.03 / 8.74 / 15.24 | 3 |
| cividis adjacent class steps (informative) | 1.79 / 1.87 / 1.97 / 1.90 | — |

Minimums: text 6.40:1 (light) / 7.91:1 (dark); non-text 3.90:1 (hatch), 4.02:1 (control border on map land).

## Review (T2, `ecc:frontend-design-direction` + `ecc:make-interfaces-feel-better`)
- Added content states table (loading, empty, partial, error incl. no-WebGL fallback, success; permission
  n/a) — the first draft only covered no-data.
- Named the signature detail (two-stroke line + class chip) so implementers keep it consistent.
- Motion: explicit transition properties, no `transition: all`, no press scale (sober tone).
- Hit areas: 24 px visual icon controls get a 40 px pseudo-element hit area; antialiased root smoothing.
- Map: section boundaries at full opacity (the draft used 70 %, which would void the measured 4.18:1);
  suppressed grid cells shown as basemap, never hatched (a hatch would reveal them, ADR-0009).
- Pending (cannot pass yet): the rendered finish gate (screenshots at 320, 375, 1024, 1440 px, keyboard,
  reduced motion) belongs to T7 once the web exists; `tnum` support in Atkinson Hyperlegible Next is to be
  verified in T3.
