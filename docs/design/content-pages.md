# Content pages — Metodología y fuentes (`/metodologia/`), Declaración de accesibilidad (`/accesibilidad/`)

Long-form prose: one column ≤ 72 ch, sticky table of contents on ≥ 1024 px (collapsible "En esta página"
on mobile), h2/h3 anchors, formulas in MathML/KaTeX with a plain-text equivalent.

## Metodología y fuentes
```
┌────────────────────────┬──────────────────────────────────────────────────────┐
│ En esta página         │ Metodología y fuentes                                │
│ · Qué mide             │ Qué mide: accesibilidad hospitalaria (E2SFCA) y      │
│ · Indicadores          │ camas por 1.000 habitantes (2SFCA)…                  │
│ · Parámetros           │                                                      │
│ · Población            │ Indicadores — formulas + "En palabras:" paragraph    │
│ · Límites              │ Parámetros (table): área de influencia 3,6 km;       │
│ · Datos publicados     │   decaimiento gaussiano β = 1,8 km; 3 hospitales más │
│ · Versiones            │   cercanos; factor titularidad pública 1,2           │
│ · Glosario             │ Población: Censo 2021 (secciones); población         │
│ · Fuentes y licencias  │   estimada (modelo) en cuadrícula de 250 m           │
│                        │ Límites (warning box): distancia en línea recta,     │
│                        │   límite de la Comunidad, perturbación del Censo,    │
│                        │   diseminados, hospitales CNH ≥ 10 camas, supresión  │
│                        │ Datos publicados: what is / is not published          │
│                        │   (ADR-0009), field dictionary per CSV               │
│                        │ Versiones: current version, changes (CHANGELOG sum.)  │
│                        │ Glosario: definition list (<dl>) with official terms  │
│                        │ Fuentes y licencias: one card per source — publisher,│
│                        │   dataset, date, licence, exact attribution text,     │
│                        │   link to the publisher's terms                      │
└────────────────────────┴──────────────────────────────────────────────────────┘
```

## Declaración de accesibilidad (RD 1112/2018 structure)
```
Declaración de accesibilidad
  Situación de cumplimiento: "parcialmente conforme" / "plenamente conforme" with UNE-EN 301549:2022
  Contenido no accesible — e.g. el mapa interactivo no permite recorrer cada zona con el teclado;
    alternativa: búsqueda, tabla de datos y fichas (links)
  Preparación de la declaración — fecha, método (autoevaluación + axe + revisión manual), última revisión
  Observaciones y datos de contacto — channel for accessibility requests (author decides the address)
  Procedimiento de aplicación — reference to the complaint procedure applicable to the publisher
  Contenido opcional — tecnologías (HTML, CSS, JS), navegadores y lectores de pantalla probados
```
The legal status (whether the site is in RD 1112/2018 scope and who the "organismo" is) is decided by the
author; the page structure is used either way as good practice.
