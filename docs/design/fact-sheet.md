# Municipality fact sheet (`/municipio/<cmun>/`) — screen and print

Pre-rendered per municipio from `sheets/municipalities/<cmun>.json`. Charts always come with a data table
(visible on screen as a "Ver datos" disclosure; always expanded in print).

## Screen (desktop, content column 960 px; mobile single column)
```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Inicio › Municipios › Getafe                                                  │
│ Getafe                                                    [Imprimir / PDF]    │
│ Municipio 28065 · 22 secciones censales · 3 hospitales    [Descargar CSV]     │
│                                                           [Ver en el mapa]    │
├──────────────────────────────────────────────────────────────────────────────┤
│ ⚠ Distancia en línea recta (sin red viaria), área de influencia 3,6 km.       │
│   No incluye hospitales fuera de la Comunidad de Madrid.                      │
├───────────────────┬───────────────────┬───────────────────┬──────────────────┤
│ Accesibilidad     │ Camas por 1.000   │ Población         │ Oferta de otros  │
│ (E2SFCA)          │ hab. (2SFCA)      │ (Censo 2021)      │ municipios       │
│ 1,48  ■ clase 3/5 │ 1,12              │ 185.180           │ 38 %             │
│ Puesto 61 de 179  │ Puesto 70 de 179  │ Padrón 2024: …    │                  │
└───────────────────┴───────────────────┴───────────────────┴──────────────────┘
│ Comparación con municipios vecinos                                            │
│ bar chart (horizontal, sorted, this municipio highlighted by outline+label)   │
│ ▸ Ver datos (table: Municipio | E2SFCA | 2SFCA | Puesto)                       │
├──────────────────────────────────────────────────────────────────────────────┤
│ Secciones censales                          locator map (static SVG, cividis)  │
│ Distribución por clase: 1 ▮▮ 4 · 2 ▮▮▮ 6 · 3 ▮▮▮▮ 7 · 4 ▮▮ 3 · 5 ▮ 2         │
│ Secciones con menor acceso (5)  | Sección | E2SFCA | Población | Hospital más │
│                                 |         |        |           | cercano (km) │
│ [Ver todas en la tabla]                                                       │
├──────────────────────────────────────────────────────────────────────────────┤
│ Hospitales en el área de influencia                                           │
│ | Hospital | Municipio | Camas | Titularidad | Distancia en línea recta |      │
├──────────────────────────────────────────────────────────────────────────────┤
│ Sensibilidad al modelo de población                                           │
│ dot plot: E2SFCA municipal per model (dasimétrico usos del suelo [base],      │
│ dasimétrico viviendas, K-means, SCHAC2, centroide, centroide ponderado)        │
│ "No calculado" shown as text when a model was not run.                         │
│ ▸ Ver datos                                                                    │
├──────────────────────────────────────────────────────────────────────────────┤
│ Fuentes y versión: Datos 20261202-3fa9c41b07de · attributions (full texts)    │
└──────────────────────────────────────────────────────────────────────────────┘
```
Mobile: KPIs stack 2 × 2 at ≥ 375 px, 1 column at 320 px; tables scroll inside their container with the
first column sticky; action buttons become a full-width row.

## Print (A4 portrait, 2 pages target)
```
┌─────────────────────────────── A4 ───────────────────────────────┐
│ Alcance · Ficha municipal                     Datos 20261202-…   │
│ GETAFE (28065)                                 Generada 02-12-2026│
│ Distancia en línea recta, 3,6 km; sin hospitales fuera de la CM. │
│ ┌─────────┬─────────┬─────────┬─────────┐   ┌───────────────────┐│
│ │E2SFCA   │2SFCA    │Población│Otros mun│   │ locator map SVG   ││
│ │1,48 c.3 │1,12     │185.180  │38 %     │   │ + legend ranges   ││
│ └─────────┴─────────┴─────────┴─────────┘   └───────────────────┘│
│ Vecinos (table, not chart)                                        │
│ Secciones con menor acceso (table)                                │
│ Hospitales (table)                                                │
│ Sensibilidad al modelo (table)                                    │
├───────────────────────────────────────────────────────────────────┤
│ footer every page: version · URL · "Distancia en línea recta …" · │
│ Fuente: INE … · Catastro … · CM CC BY 4.0 · CNH 2025 · p. 1/2     │
└───────────────────────────────────────────────────────────────────┘
```
Print rules in `DESIGN.md §9`: no interactive map, no buttons, class numbers printed next to every swatch.
