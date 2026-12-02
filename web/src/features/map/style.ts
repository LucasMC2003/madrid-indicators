/**
 * Pure MapLibre style builder for the map view (DESIGN.md §7). No MapLibre runtime import: types only, so this
 * module stays out of the lazy map chunk's way and is unit-testable.
 */
import type {
  DataDrivenPropertyValueSpecification,
  ExpressionSpecification,
  FilterSpecification,
  LayerSpecification,
  StyleSpecification,
} from "maplibre-gl";
import type { Breaks } from "@/lib/classes";
import { POPULATION_BANDS, TOKENS, sequentialPalette } from "@/lib/tokens";
import type { Layer, Selection, SelectionKind } from "@/lib/url-state";

export const INDICATOR_SOURCE = "indicators";
export const BASEMAP_SOURCE = "basemap";
export const NODATA_PATTERN = "nodata-hatch";
export const BASEMAP_ATTRIBUTION = "© OpenStreetMap contributors, Protomaps";
export const HOSPITAL_ICONS = ["hospital-s", "hospital-m", "hospital-l", "hospital-none"] as const;
export type HospitalIcon = (typeof HOSPITAL_ICONS)[number];

export type IndicatorField = "e2sfca" | "two_sfca";
export type IndicatorBreaks = Partial<Record<IndicatorField, Breaks>>;

/** Source layers of indicators.pmtiles and the property that identifies each feature. */
export const SOURCE_LAYER_IDS = {
  sections: "section_id",
  municipalities: "cmun",
  zbs: "zbs_code",
  facilities: "facility_id",
} as const;

const SELECTABLE: Record<Exclude<SelectionKind, "hospital">, keyof typeof SOURCE_LAYER_IDS> = {
  seccion: "sections",
  municipio: "municipalities",
  zbs: "zbs",
};

const INK = TOKENS["ink-950"];
const WHITE = TOKENS.white;
const SECTIONS_MINZOOM = 11;

const isNumber = (field: string): FilterSpecification => ["==", ["typeof", ["get", field]], "number"];
const notNumber = (field: string): FilterSpecification => ["!=", ["typeof", ["get", field]], "number"];
const none = (field: string): FilterSpecification => ["==", ["get", field], ""];

/** Class colour per section: `case` chain so upper bounds are inclusive exactly like `classOf`. */
export function indicatorFillColor(field: IndicatorField, breaks: Breaks): DataDrivenPropertyValueSpecification<string> {
  const palette = sequentialPalette(breaks.upper.length);
  if (palette.length === 1) return palette[0];
  const value: ExpressionSpecification = ["to-number", ["get", field]];
  const branches = breaks.upper.slice(0, -1).flatMap((bound, i) => [["<=", value, bound], palette[i]]);
  return ["case", ...branches, palette[palette.length - 1]] as ExpressionSpecification;
}

export function populationFillColor(): ExpressionSpecification {
  const pairs = POPULATION_BANDS.flatMap((b) => [b.band, b.color]);
  return ["match", ["get", "band"], ...pairs, "rgba(0,0,0,0)"] as unknown as ExpressionSpecification;
}

export function hospitalIconExpression(): ExpressionSpecification {
  return [
    "case",
    ["!=", ["typeof", ["get", "beds"]], "number"],
    "hospital-none",
    ["<", ["get", "beds"], 200],
    "hospital-s",
    ["<", ["get", "beds"], 500],
    "hospital-m",
    "hospital-l",
  ];
}

type Visibility = "visible" | "none";

/** Visibility of every switchable layer for a layer choice and the ZBS toggle. */
export function layerVisibility(capa: Layer, zbs: boolean): Record<string, Visibility> {
  const on = (condition: boolean): Visibility => (condition ? "visible" : "none");
  return {
    "e2sfca-fill": on(capa === "e2sfca"),
    "e2sfca-nodata": on(capa === "e2sfca"),
    "two_sfca-fill": on(capa === "two_sfca"),
    "two_sfca-nodata": on(capa === "two_sfca"),
    "poblacion-fill": on(capa === "poblacion"),
    "zbs-casing": on(zbs),
    "zbs-core": on(zbs),
  };
}

interface LineSpec {
  id: string;
  sourceLayer: string;
  width: number;
  color: string;
  dash?: number[];
  minzoom?: number;
  filter?: FilterSpecification;
}

function line({ id, sourceLayer, width, color, dash, minzoom, filter }: LineSpec): LayerSpecification {
  return {
    id,
    type: "line",
    source: INDICATOR_SOURCE,
    "source-layer": sourceLayer,
    ...(minzoom === undefined ? {} : { minzoom }),
    ...(filter ? { filter } : {}),
    layout: { "line-join": "round", "line-cap": "round" },
    paint: { "line-color": color, "line-width": width, ...(dash ? { "line-dasharray": dash } : {}) },
  };
}

function twoStroke(name: string, sourceLayer: string, core: number, casing: number, extra: Partial<LineSpec> = {}) {
  return [
    line({ id: `${name}-casing`, sourceLayer, width: casing, color: WHITE, ...extra, dash: undefined }),
    line({ id: `${name}-core`, sourceLayer, width: core, color: INK, ...extra }),
  ];
}

function fill(id: string, sourceLayer: string, filter: FilterSpecification | undefined, paint: Record<string, unknown>) {
  return {
    id,
    type: "fill",
    source: INDICATOR_SOURCE,
    "source-layer": sourceLayer,
    ...(filter ? { filter } : {}),
    paint,
  } as LayerSpecification;
}

function indicatorLayers(field: IndicatorField, breaks: Breaks | undefined): LayerSpecification[] {
  const color = breaks ? indicatorFillColor(field, breaks) : TOKENS["map-nodata-bg"];
  return [
    fill(`${field}-fill`, "sections", isNumber(field), { "fill-color": color, "fill-opacity": 1 }),
    fill(`${field}-nodata`, "sections", notNumber(field), { "fill-pattern": NODATA_PATTERN }),
  ];
}

function selectedLayers(kind: Exclude<SelectionKind, "hospital">): LayerSpecification[] {
  const sourceLayer = SELECTABLE[kind];
  const filter = none(SOURCE_LAYER_IDS[sourceLayer]);
  return [
    line({ id: `selected-${kind}-casing`, sourceLayer, width: 6, color: WHITE, filter }),
    line({ id: `selected-${kind}-core`, sourceLayer, width: 3, color: INK, filter }),
    line({ id: `selected-${kind}-inner`, sourceLayer, width: 1, color: WHITE, filter }),
  ];
}

function hoverLayers(): LayerSpecification[] {
  return (["sections", "municipalities"] as const).flatMap((sourceLayer) => {
    const filter = none(SOURCE_LAYER_IDS[sourceLayer]);
    return [
      line({ id: `hover-${sourceLayer}-casing`, sourceLayer, width: 4, color: WHITE, filter }),
      line({ id: `hover-${sourceLayer}-core`, sourceLayer, width: 2, color: INK, filter }),
    ];
  });
}

function hospitalLayers(): LayerSpecification[] {
  return [
    {
      id: "selected-hospital",
      type: "circle",
      source: INDICATOR_SOURCE,
      "source-layer": "facilities",
      filter: none("facility_id"),
      paint: {
        "circle-radius": 24,
        "circle-color": "rgba(0,0,0,0)",
        "circle-stroke-width": 3,
        "circle-stroke-color": INK,
      },
    },
    {
      id: "hospitals",
      type: "symbol",
      source: INDICATOR_SOURCE,
      "source-layer": "facilities",
      layout: {
        "icon-image": hospitalIconExpression(),
        "icon-allow-overlap": true,
        "icon-ignore-placement": true,
        "symbol-sort-key": ["coalesce", ["get", "beds"], 0],
      },
    },
  ];
}

export interface OverlayOptions {
  breaks: IndicatorBreaks;
  capa: Layer;
  zbs: boolean;
}

/** Data layers in drawing order: fills → boundaries → hover/selected → hospitals (DESIGN §7.1, §7.3). */
export function buildOverlayLayers({ breaks, capa, zbs }: OverlayOptions): LayerSpecification[] {
  const layers: LayerSpecification[] = [
    ...indicatorLayers("e2sfca", breaks.e2sfca),
    ...indicatorLayers("two_sfca", breaks.two_sfca),
    fill("poblacion-fill", "grid_250m", undefined, { "fill-color": populationFillColor(), "fill-opacity": 1 }),
    ...twoStroke("sections", "sections", 0.75, 2, { minzoom: SECTIONS_MINZOOM }),
    ...twoStroke("zbs", "zbs", 1.5, 3.5, { dash: [4, 3] }),
    ...twoStroke("municipalities", "municipalities", 2, 4),
    ...hoverLayers(),
    ...selectedLayers("seccion"),
    ...selectedLayers("zbs"),
    ...selectedLayers("municipio"),
    ...hospitalLayers(),
  ];
  const visibility = layerVisibility(capa, zbs);
  return layers.map((layer) =>
    layer.id in visibility ? ({ ...layer, layout: { ...layer.layout, visibility: visibility[layer.id] } } as LayerSpecification) : layer,
  );
}

/** Filters of the highlight layers for a selection (empty-id filters hide them). */
export function selectionFilters(selection: Selection | null): Record<string, FilterSpecification> {
  const filters: Record<string, FilterSpecification> = {};
  for (const kind of Object.keys(SELECTABLE) as Exclude<SelectionKind, "hospital">[]) {
    const field = SOURCE_LAYER_IDS[SELECTABLE[kind]];
    const id = selection?.kind === kind ? selection.id : "";
    for (const part of ["casing", "core", "inner"]) filters[`selected-${kind}-${part}`] = ["==", ["get", field], id];
  }
  filters["selected-hospital"] = ["==", ["get", "facility_id"], selection?.kind === "hospital" ? selection.id : ""];
  return filters;
}

/** Filters of the hover layers for a hovered feature id per source layer. */
export function hoverFilters(hovered: { sourceLayer: "sections" | "municipalities"; id: string } | null) {
  const filters: Record<string, FilterSpecification> = {};
  for (const sourceLayer of ["sections", "municipalities"] as const) {
    const id = hovered?.sourceLayer === sourceLayer ? hovered.id : "";
    for (const part of ["casing", "core"]) filters[`hover-${sourceLayer}-${part}`] = ["==", ["get", SOURCE_LAYER_IDS[sourceLayer]], id];
  }
  return filters;
}

/** Basemap symbol layers kept as orientation labels: town and neighbourhood names. */
const LABEL_LAYERS = /^places_(locality|subplace)$/;
const LABEL_HALO_WIDTH = 1.5;

/**
 * Basemap areas go below the choropleth, roads above it (white, 40 %). Place names become ink labels with a white
 * halo so they stay legible over every class; other symbol layers are dropped. Glyphs are self-hosted next to the
 * basemap (no third-party font requests).
 */
export function splitBasemapLayers(layers: LayerSpecification[]) {
  const below = layers.filter((l) => l.type === "background" || l.type === "fill");
  const above = layers
    .filter((l) => l.type === "line" && /^(roads|bridges|tunnels)/.test(l.id))
    .map((l) => ({ ...l, paint: { ...(l as { paint?: object }).paint, "line-color": TOKENS["map-road"], "line-opacity": 0.4 } }) as LayerSpecification);
  const labels = layers
    .filter((l) => l.type === "symbol" && LABEL_LAYERS.test(l.id))
    .map(
      (l) =>
        ({
          ...l,
          paint: {
            ...(l as { paint?: object }).paint,
            "text-color": TOKENS["ink-950"],
            "text-halo-color": WHITE,
            "text-halo-width": LABEL_HALO_WIDTH,
          },
        }) as LayerSpecification,
    );
  return { below, above, labels };
}

export interface StyleOptions {
  tilesUrl: string;
  basemapUrl: string;
  /** Glyph URL template (`{fontstack}/{range}.pbf`), or "" when no glyphs are served: labels are then omitted. */
  glyphsUrl: string;
  basemapLayers: LayerSpecification[];
  overlays: LayerSpecification[];
}

export function buildStyle({ tilesUrl, basemapUrl, glyphsUrl, basemapLayers, overlays }: StyleOptions): StyleSpecification {
  const split = basemapUrl ? splitBasemapLayers(basemapLayers) : { below: [], above: [], labels: [] };
  const { below, above } = split;
  const labels = glyphsUrl ? split.labels : [];
  const land: LayerSpecification = { id: "land", type: "background", paint: { "background-color": TOKENS["map-land"] } };
  const firstBoundary = overlays.findIndex((l) => l.id === "sections-casing");
  const fills = firstBoundary < 0 ? overlays : overlays.slice(0, firstBoundary);
  const rest = firstBoundary < 0 ? [] : overlays.slice(firstBoundary);
  // Labels go over the boundaries but under the hospitals, which keep placement priority.
  const hospitals = rest.findIndex((l) => l.id === "hospitals");
  const top = hospitals < 0 ? [...rest, ...labels] : [...rest.slice(0, hospitals), ...labels, ...rest.slice(hospitals)];
  return {
    version: 8,
    ...(labels.length ? { glyphs: glyphsUrl } : {}),
    sources: {
      [INDICATOR_SOURCE]: { type: "vector", url: `pmtiles://${tilesUrl}`, promoteId: { ...SOURCE_LAYER_IDS } },
      ...(basemapUrl ? { [BASEMAP_SOURCE]: { type: "vector", url: `pmtiles://${basemapUrl}`, attribution: BASEMAP_ATTRIBUTION } } : {}),
    },
    layers: [...(below.length ? below : [land]), ...fills, ...above, ...top],
  } as StyleSpecification;
}
