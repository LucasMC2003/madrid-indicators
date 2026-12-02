"""Fixed provenance texts and parameters written to every manifest (docs/DATA_PRODUCT.md)."""

from engine.export.contracts import Attribution
from engine.export.disclosure import CELL_SIZE_M, MIN_DWELLINGS, MIN_POPULATION, ROUNDING_BASE
from engine.indicators.two_step_fca import E2SFCAParams

_PARAMS = E2SFCAParams()
_MENTAL_HEALTH = "Hospitales de salud mental y tratamiento de toxicomanías"

DATA_DATES = {
    "censo": "2021-01-01",
    "padron": "2024-01-01",
    "catastro": "2025-01-17",
    "cnh": "2024-12-31",
    "boundaries": "2024",
    "zbs": "2019",
}
PARAMETERS: dict[str, float | int | str] = {
    "distance": "euclidean",
    "d0_m": _PARAMS.d0_m,
    "beta_m": _PARAMS.beta_m,
    "k": _PARAMS.k,
    "bed_weight": _PARAMS.bed_weight,
    "class_bonus_weight": _PARAMS.class_bonus_weight,
    "class_bonus_general": _PARAMS.class_bonus["Hospitales Generales"],
    "class_bonus_mental_health": _PARAMS.class_bonus[_MENTAL_HEALTH],
    "class_bonus_other": _PARAMS.class_bonus["default"],
    **{f"ownership_factor_{owner}": factor for owner, factor in _PARAMS.ownership_factor.items()},
    "unit": "per 1,000 inhabitants",
    "demand_model": "dasymetric_landuse",
}
DISCLOSURE: dict[str, float | int | str] = {
    "grid_cell_m": CELL_SIZE_M,
    "rounding_base": ROUNDING_BASE,
    "min_population": MIN_POPULATION,
    "min_dwellings": MIN_DWELLINGS,
    "complementary": "section and municipality",
}
ATTRIBUTIONS = [
    Attribution(
        source="INE",
        text="Fuente: INE. Censo de Población y Viviendas 2021.",
        licence="INE reuse terms",
        url="https://www.ine.es/aviso_legal",
    ),
    Attribution(
        source="Catastro",
        text="Fuente: Dirección General del Catastro (Ministerio de Hacienda), datos a 17-01-2025. "
        "Elaboración propia a partir de datos transformados.",
        licence="Licencia-tipo de descarga masiva, Resolución DGC 23-03-2011 (docs/LICENSING.md)",
        url="https://www.catastro.hacienda.gob.es/documentos/normativa/res_230311.pdf",
    ),
    Attribution(
        source="Comunidad de Madrid",
        text="Fuente de los datos: Comunidad de Madrid (Instituto de Estadística, Nomecalles; "
        "zonas básicas de salud, datos a 03-06-2024).",
        licence="CC BY 4.0",
        url="https://datos.comunidad.madrid",
    ),
    Attribution(
        source="Ministerio de Sanidad",
        text="Ministerio de Sanidad, Catálogo Nacional de Hospitales 2025 (datos a 31-12-2024). "
        "Elaboración propia; no altera el significado de los datos.",
        licence="Ministerio de Sanidad reuse terms",
        url="https://www.sanidad.gob.es",
    ),
    Attribution(
        source="OpenStreetMap",
        text="© OpenStreetMap contributors, Protomaps.",
        licence="ODbL 1.0",
        url="https://www.openstreetmap.org/copyright",
    ),
]
METHOD_NOTE = (
    "Accesibilidad medida en distancia en línea recta (sin red viaria), área de influencia de 3,6 km. "
    "No incluye hospitales fuera de la Comunidad de Madrid."
)
