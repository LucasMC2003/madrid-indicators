# Table view (`/datos/?nivel=municipios|secciones|zbs`)

The accessible equivalent of the map (WCAG 1.1.1 / 1.3.1): every value on the map is here, sortable,
filterable and downloadable.

## Desktop
```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ Datos por zona                                                                    │
│ [ Municipios (179) ][ Secciones censales (4.417) ][ Zonas básicas de salud (286) ]│ ← tabs (role=tablist)
├──────────────────────────────────────────────────────────────────────────────────┤
│ Filtrar  [ Municipio ▾ ]  [ Buscar por nombre o código      ]   [Descargar CSV ↓] │
│ 4.417 secciones · ordenado por Accesibilidad, de menor a mayor   (aria-live)      │
├────────────┬────────────┬───────────────┬────────┬─────────┬─────────┬───────────┤
│ Sección ⇅  │ Municipio ⇅│ Accesibilidad │ Clase  │ 2SFCA ⇅ │Población│ Oferta de │
│            │            │ (E2SFCA) ▲    │        │         │(Censo21)│ otros mun.│
├────────────┼────────────┼───────────────┼────────┼─────────┼─────────┼───────────┤
│ 2806501004 │ Getafe     │          0,12 │ ■ 1/5  │    0,08 │   1.284 │      64 % │
│ …          │            │               │        │         │         │           │
├────────────┴────────────┴───────────────┴────────┴─────────┴─────────┴───────────┤
│ Mostrando 1–50 de 4.417     [‹ Anterior]  Página 1 de 89  [Siguiente ›]           │
└──────────────────────────────────────────────────────────────────────────────────┘
```
- Sort: column header is a `<button>` inside `<th aria-sort>`; ▲/▼ glyph plus text in the live region.
- Numbers right-aligned, tabular; codes in mono; null → "Sin datos" (text, muted).
- Row action: name links to the fact sheet (municipio) or to `/?sel=<id>` (sección, ZBS).
- ZBS tab shows `Población estimada (modelo)` and `Padrón 2019` as two labelled columns.
- CSV: downloads the full published table of the current level for the pinned version
  (`tables/<level>.csv`), not just the filtered page; button text states size: "Descargar CSV (1,2 MB)".
  A second link "Diccionario de campos" goes to Metodología.

## Mobile (320–375 px)
Tabs become a segmented control that wraps onto two lines if needed; the table keeps columns and scrolls
horizontally inside its own region (`role="region"`, `aria-label`, `tabindex=0`) with the first column
sticky and a "Desliza para ver más columnas →" hint; sort via a "Ordenar por" select above the table.
