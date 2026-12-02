# Design — wireframes (stage 3, T2)

Tokens, palettes and rules live only in `../../DESIGN.md`. These files show layout and content, not style.
UI copy is Spanish and uses the glossary in `../DATA_PRODUCT.md`; numbers below are placeholders.

| File | Screen |
|---|---|
| `map-view.md` | Mapa (desktop ≥ 1024 px, mobile 320–375 px) |
| `fact-sheet.md` | Ficha de municipio (screen + print A4) |
| `table-view.md` | Tabla de datos (municipios / secciones censales / ZBS, CSV) |
| `content-pages.md` | Metodología y fuentes; Declaración de accesibilidad |
| `contrast_check.py` | Contrast measurement for the DESIGN.md tokens (`uv run python docs/design/contrast_check.py`) |

## Routes (proposal for T3 freeze)
`/` mapa · `/municipio/<cmun>/` ficha · `/datos/` tabla (`?nivel=municipios|secciones|zbs`) ·
`/metodologia/` · `/accesibilidad/`. Map URL state: `?capa=e2sfca|two_sfca|poblacion&zbs=1&sel=<id>&z=&lat=&lon=`.

## Global shell (all pages)
```
┌──────────────────────────────────────────────────────────────────────────────┐
│ [Saltar al contenido]  (visible on focus only)                               │
│ Alcance  Accesibilidad hospitalaria · Comunidad de Madrid                    │
│          Mapa   Datos   Metodología   Accesibilidad        [Datos 20261202-…]│
├──────────────────────────────────────────────────────────────────────────────┤
│ <main> page content                                                          │
├──────────────────────────────────────────────────────────────────────────────┤
│ Fuentes: INE (Censo 2021) · D. G. del Catastro (17-01-2025) · Comunidad de   │
│ Madrid (CC BY 4.0) · Ministerio de Sanidad, CNH 2025 · © OpenStreetMap,      │
│ Protomaps.  Distancia en línea recta, 3,6 km.  Declaración de accesibilidad  │
└──────────────────────────────────────────────────────────────────────────────┘
```
Mobile (< 768 px): nav collapses into a "Menú" button (40 px, `aria-expanded`) opening a full-width list;
the version pill moves into the menu and the footer.
