# Map view (`/`)

Personas: municipal technician (worst sections in my municipio), regional planner (worst ZBS, supply from
other municipios), analyst. Everything shown on the map is also reachable through search, the side panel,
the table (`/datos/`) and the fact sheets.

## Desktop (≥ 1024 px)
```
┌────────────────────────────────────────────────────────────────────────────────────────────┐
│ header (shell)                                                                              │
├───────────────────────────────┬────────────────────────────────────────────────────────────┤
│ SIDE PANEL 400 px (scrolls)   │ MAP                                                        │
│                               │ ┌───────────────────────────────────┐          ┌────┐      │
│ Buscar                        │ │ Capa (radio group)                │          │ +  │ 40px │
│ ┌───────────────────────────┐ │ │ (•) Accesibilidad (E2SFCA)        │          ├────┤      │
│ │ Municipio, sección o ZBS ⌕│ │ │ ( ) Camas por 1.000 hab. (2SFCA)  │          │ −  │      │
│ └───────────────────────────┘ │ │ ( ) Población estimada (modelo)   │          ├────┤      │
│  combobox, results grouped:   │ │ [✓] Zonas básicas de salud        │          │ ⌂  │ reset│
│  Municipios / Secciones / ZBS │ │ [✓] Hospitales                    │          └────┘      │
│                               │ └───────────────────────────────────┘                      │
│ ┌ i ────────────────────────┐ │                                                            │
│ │ Distancia en línea recta  │ │            choropleth (cividis) + boundaries               │
│ │ (sin red viaria), área de │ │                 + hospital markers [H]                     │
│ │ influencia 3,6 km. No     │ │                                                            │
│ │ incluye hospitales fuera  │ │                                                            │
│ │ de la Comunidad. Más info │ │ ┌ Leyenda ──────────────────────┐                          │
│ └───────────────────────────┘ │ │ Accesibilidad hospitalaria    │                          │
│                               │ │ camas ponderadas / 1.000 hab. │                          │
│ — nothing selected —          │ │ ■ 0,00 – 0,85  menor acceso   │                          │
│ "Selecciona una zona en el    │ │ ■ 0,85 – 1,40                 │                          │
│ mapa o búscala." + link       │ │ ■ 1,40 – 2,10                 │                          │
│ "Ver como tabla"              │ │ ■ 2,10 – 3,05                 │                          │
│                               │ │ ■ 3,05 – 6,90  mayor acceso   │                          │
│                               │ │ ▨ Sin datos                   │                          │
│                               │ │ [H] <200  [H] 200–499 [H] ≥500│                          │
│                               │ └───────────────────────────────┘                          │
│ Datos 20261202-3fa9c41b07de   │      Censo 2021 · CNH 2025 · Catastro 2025-01  © OSM, …(i) │
└───────────────────────────────┴────────────────────────────────────────────────────────────┘
```

### Side panel — selection (sección censal)
```
┌───────────────────────────────┐
│ ← Volver a Getafe        [✕]  │  breadcrumb: municipio › sección; ✕ clears (Esc)
│ Sección censal 2806501004     │  h2, mono code
│ Getafe · ZBS Getafe Norte     │  links to ficha / ZBS
│                               │
│ Accesibilidad (E2SFCA)        │
│ 1,32   clase 2 de 5           │  text-kpi + swatch + class text
│ camas ponderadas por 1.000 h. │
│ Puesto 2.910 de 4.417 (región)│
│ Puesto 41 de 112 (municipio)  │
│                               │
│ Camas por 1.000 hab. (2SFCA)  │  1,05
│ Población (Censo 2021)  1.284 │  "Fuente: INE"
│ Oferta de otros municipios 64%│  share_supply_outside_municipality
│ Hospital más cercano          │
│  H. U. de Getafe · 2,4 km     │  "en línea recta"
│                               │
│ [Ver ficha de Getafe]  primary│
│ [Copiar enlace]     secondary │
└───────────────────────────────┘
```
ZBS selection: same block with `población estimada (modelo)` and `padrón 2019` labelled separately.
Municipio selection: summary + "Ver ficha" + "Secciones con menor acceso" (top 5 list, links select them).
Grid cell (population layer): band only — "Población estimada (modelo): 100–249 habitantes" — no exact value.
`aria-live="polite"` region at the panel top announces the selection in one sentence.

Border municipio (`community_border`): extra `warning` note under the KPI.
Section without data: "Sin datos: la sección no tiene población modelada." with hatch swatch.

## Mobile (320–375 px)
```
┌─────────────────────────────┐      ┌─────────────────────────────┐
│ Alcance            [Menú]   │      │ Alcance            [Menú]   │
├─────────────────────────────┤      ├─────────────────────────────┤
│┌───────────────────────┐┌──┐│      │                             │
││ Buscar municipio…   ⌕ ││☰ ││ ←capa│   map (top 40 % visible)    │
│└───────────────────────┘└──┘│      │                       [+]   │
│                        [+]  │      │                       [−]   │
│        MAP (full)      [−]  │      ├══════════ ▬▬ ═══════════════┤ ← sheet handle
│                        [⌂]  │      │ Sección 2806501004    [✕]   │   (button, 44 px)
│                             │      │ Getafe · ZBS Getafe Norte   │
│                             │      │ Accesibilidad  1,32 ■ 2 de 5│
│ ⚠ Distancia en línea recta, │      │ Puesto 2.910 de 4.417       │
│   3,6 km. Más info          │      │ …                           │
├══════════ ▬▬ ═══════════════┤      │ [Ver ficha]                 │
│ [Leyenda] [Selección]       │      │ Datos 20261202-… (i) Fuentes│
│ ■ 0,00–0,85 … ▨ Sin datos   │      └─────────────────────────────┘
│ Datos 20261202-… (i) Fuentes│        expanded sheet (selection)
└─────────────────────────────┘
  collapsed sheet (legend peek)
```
- Bottom sheet with two tabs (Leyenda / Selección), three snap points (peek 25 %, half, full); the handle is
  a real button ("Expandir panel"), dragging is optional (2.5.7). At 320 px the search field and the layer
  button share one row; the layer switcher opens as a sheet.
- The method note stays visible as a one-line chip; tapping opens the full text.
- Attribution: compact (i) control 24 px, expands over the map.

## Keyboard and screen reader
Tab order: skip link → header → search → layer switcher → map (focusable region, label "Mapa de
accesibilidad; usa las flechas para desplazar, + y − para el zoom; para consultar zonas usa la búsqueda o la
tabla") → zoom buttons → legend → side panel. `Esc` closes popovers/clears selection; focus returns to the
trigger. Polygons are not tab stops (by design; table + search cover them).

## States (see `DESIGN.md §6 Content states`)
```
Loading                          Error (tiles or WebGL)               Search, no results
┌──────────────────────────┐     ┌──────────────────────────────┐     ┌──────────────────────────┐
│ ░░░░░░░░░░ (title)       │     │ ⓘ No se ha podido cargar el  │     │ No hay resultados para   │
│ ░░░░░░ ░░░░ (KPI)        │     │   mapa (sin conexión con los │     │ «getafe nort». Prueba con│
│ Cargando datos…          │     │   datos).                    │     │ el código INE o la tabla.│
│ (aria-busy, fixed height)│     │ [Reintentar] [Ver como tabla]│     │ [Ver como tabla]         │
└──────────────────────────┘     └──────────────────────────────┘     └──────────────────────────┘
```
