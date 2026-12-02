/**
 * MapLibre runtime, loaded only through `import("./engine")` from the map canvas so maplibre-gl, pmtiles and
 * the basemap layers stay out of the initial JS.
 */
import "maplibre-gl/dist/maplibre-gl.css";
import { layers as basemapLayers, namedFlavor } from "@protomaps/basemaps";
import {
  addProtocol,
  AttributionControl,
  Map as MapLibreMap,
  setWorkerUrl,
  type AddProtocolAction,
  type FilterSpecification,
  type LayerSpecification,
  type MapGeoJSONFeature,
} from "maplibre-gl";
import { PMTiles, Protocol } from "pmtiles";
import mapCopy from "@/copy/es/map.json";
import { TOKENS } from "@/lib/tokens";
import type { Layer, MapView, Selection } from "@/lib/url-state";
import { mapImages, PIXEL_RATIO } from "./icons";
import {
  BASEMAP_SOURCE,
  buildOverlayLayers,
  buildStyle,
  hoverFilters,
  INDICATOR_SOURCE,
  layerVisibility,
  selectionFilters,
  type IndicatorBreaks,
} from "./style";
import type { PickedFeature } from "./view";

const copy = { map: mapCopy };

/** Region extent (basemap extract bbox), used when the URL has no view. */
export const REGION_BOUNDS: [number, number, number, number] = [-4.58, 39.88, -3.05, 41.17];
const MAX_ZOOM = 16;
const MIN_ZOOM = 6;
const EASE_MS = 300;

export type MapFailure = "tiles" | "webgl";

export interface MapCallbacks {
  onReady: () => void;
  onError: (failure: MapFailure) => void;
  onClick: (features: PickedFeature[], zoom: number) => void;
  onHover: (feature: PickedFeature | null, point: { x: number; y: number } | null) => void;
  onMoveEnd: (view: MapView) => void;
}

export interface MapInit {
  container: HTMLElement;
  tilesUrl: string;
  basemapUrl: string;
  glyphsUrl: string;
  breaks: IndicatorBreaks;
  capa: Layer;
  zbs: boolean;
  view: MapView | null;
  reducedMotion: boolean;
}

export interface MapController {
  setLayers: (capa: Layer, zbs: boolean) => void;
  setSelection: (selection: Selection | null) => void;
  fitBbox: (bbox: [number, number, number, number], duration: number) => void;
  zoomBy: (delta: number, duration: number) => void;
  resetView: (duration: number) => void;
  destroy: () => void;
}

let setup: Promise<void> | null = null;
const protocol = new Protocol();

/**
 * Registers the pmtiles protocol and the MapLibre worker once. The bundled chunk's import.meta.url is not next to
 * the worker, so its emitted asset is fetched and started from a blob URL with a JavaScript MIME type: static
 * hosts that serve `.mjs` as application/octet-stream (like scripts/serve-static.mjs) would block it otherwise.
 */
function prepare(): Promise<void> {
  setup ??= (async () => {
    addProtocol("pmtiles", protocol.tilev4 as AddProtocolAction);
    const response = await fetch(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url));
    if (!response.ok) throw new Error(`MapLibre worker: HTTP ${response.status}`);
    const blob = new Blob([await response.text()], { type: "text/javascript" });
    setWorkerUrl(URL.createObjectURL(blob));
  })();
  setup.catch(() => {
    setup = null;
  });
  return setup;
}

/** MapLibre needs absolute glyph URLs; `new URL` would percent-encode the `{fontstack}` placeholders. */
function absoluteTemplate(template: string): string {
  return template.startsWith("/") ? `${window.location.origin}${template}` : template;
}

/** A missing glyph range only drops some label characters; it must not turn the map into an error state. */
function isGlyphError(event: unknown): boolean {
  const error = (event as { error?: { message?: string; url?: string } }).error;
  return /\.pbf|glyph/i.test(`${error?.url ?? ""} ${error?.message ?? ""}`);
}

function basemap(basemapUrl: string): LayerSpecification[] {
  if (!basemapUrl) return [];
  const flavor = {
    ...namedFlavor("light"),
    background: TOKENS["map-land"],
    earth: TOKENS["map-land"],
    water: TOKENS["map-water"],
    park_a: TOKENS["map-park"],
    park_b: TOKENS["map-park"],
    wood_a: TOKENS["map-park"],
    wood_b: TOKENS["map-park"],
  };
  return basemapLayers(BASEMAP_SOURCE, flavor, { lang: "es" });
}

const INTERACTIVE_LAYERS = ["hospitals", "e2sfca-fill", "e2sfca-nodata", "two_sfca-fill", "two_sfca-nodata", "poblacion-fill", "municipalities-core"];

function picked(features: MapGeoJSONFeature[]): PickedFeature[] {
  return features.map((f) => ({ layer: f.sourceLayer ?? "", properties: f.properties ?? {} }));
}

function setFilters(map: MapLibreMap, filters: Record<string, FilterSpecification>) {
  for (const [id, filter] of Object.entries(filters)) if (map.getLayer(id)) map.setFilter(id, filter);
}

function wireEvents(map: MapLibreMap, callbacks: MapCallbacks) {
  const query = (point: { x: number; y: number }) =>
    map.queryRenderedFeatures([point.x, point.y], { layers: INTERACTIVE_LAYERS.filter((id) => map.getLayer(id)) });

  map.on("click", (event) => {
    const zoom = map.getZoom();
    // Municipalities have no fill: a click inside one is resolved through the section or grid cell under it.
    const features = picked(query(event.point));
    const cmun = features.find((f) => f.layer === "sections" || f.layer === "grid_250m")?.properties.cmun;
    if (typeof cmun === "string") features.push({ layer: "municipalities", properties: { cmun } });
    callbacks.onClick(features, zoom);
  });

  let hovered: string | null = null;
  map.on("mousemove", (event) => {
    const [first] = picked(query(event.point)).sort((a, b) => Number(b.layer === "facilities") - Number(a.layer === "facilities"));
    const key = first ? `${first.layer}:${String(first.properties.section_id ?? first.properties.facility_id ?? first.properties.cell_id ?? "")}` : null;
    map.getCanvas().style.cursor = first ? "pointer" : "";
    if (key !== hovered) {
      hovered = key;
      const id = first?.layer === "sections" ? String(first.properties.section_id ?? "") : null;
      setFilters(map, hoverFilters(id ? { sourceLayer: "sections", id } : null));
    }
    callbacks.onHover(first ?? null, first ? event.point : null);
  });
  map.on("mouseout", () => {
    hovered = null;
    setFilters(map, hoverFilters(null));
    callbacks.onHover(null, null);
  });

  map.on("moveend", () => {
    const center = map.getCenter();
    callbacks.onMoveEnd({ z: map.getZoom(), lat: center.lat, lon: center.lng });
  });

  let ready = false;
  // Once an error was reported, a later "idle" must not clear it (the map would show no data and no message).
  let failed = false;
  const images = new Map(mapImages().map((image) => [image.id, image.data]));
  map.setMissingStyleImageResolver((id) => {
    const data = images.get(id);
    if (data && !map.hasImage(id)) map.addImage(id, data, { pixelRatio: PIXEL_RATIO });
  });
  map.once("load", () => {
    map.once("idle", () => {
      ready = true;
      if (!failed) callbacks.onReady();
    });
  });
  map.on("error", (event) => {
    const sourceId = (event as { sourceId?: string }).sourceId;
    if (sourceId === INDICATOR_SOURCE || (!ready && !isGlyphError(event))) {
      failed = true;
      callbacks.onError("tiles");
    }
  });
  map.getCanvas().addEventListener("webglcontextlost", () => {
    failed = true;
    callbacks.onError("webgl");
  });
}

const NOOP: MapController = { setLayers() {}, setSelection() {}, fitBbox() {}, zoomBy() {}, resetView() {}, destroy() {} };

export async function createMap(init: MapInit, callbacks: MapCallbacks): Promise<MapController> {
  try {
    await prepare();
    // Open the archive here (shared with the protocol) so a missing or unreachable file is a visible error.
    const archive = protocol.get(init.tilesUrl) ?? new PMTiles(init.tilesUrl);
    await archive.getHeader();
    protocol.add(archive);
  } catch {
    callbacks.onError("tiles");
    return NOOP;
  }
  const style = buildStyle({
    tilesUrl: init.tilesUrl,
    basemapUrl: init.basemapUrl,
    glyphsUrl: absoluteTemplate(init.glyphsUrl),
    basemapLayers: basemap(init.basemapUrl),
    overlays: buildOverlayLayers({ breaks: init.breaks, capa: init.capa, zbs: init.zbs }),
  });
  const camera = init.view
    ? { center: [init.view.lon, init.view.lat] as [number, number], zoom: init.view.z }
    : { bounds: REGION_BOUNDS };

  let map: MapLibreMap;
  try {
    map = new MapLibreMap({
      container: init.container,
      style,
      ...camera,
      minZoom: MIN_ZOOM,
      maxZoom: MAX_ZOOM,
      attributionControl: false,
      fadeDuration: init.reducedMotion ? 0 : 300,
      dragRotate: false,
      pitchWithRotate: false,
      locale: {
        "Map.Title": copy.map.mapLabel,
        "AttributionControl.ToggleAttribution": "Mostrar u ocultar la atribución",
      },
    });
  } catch {
    callbacks.onError("webgl");
    return NOOP;
  }
  map.touchZoomRotate.disableRotation();
  map.addControl(new AttributionControl({ compact: window.matchMedia("(max-width: 767px)").matches }), "bottom-right");
  wireEvents(map, callbacks);

  // Changes requested before the style finished loading are re-applied on every style update.
  let pendingSelection: Selection | null = null;
  let pendingLayers = { capa: init.capa, zbs: init.zbs };
  const applySelection = () => setFilters(map, selectionFilters(pendingSelection));
  const applyLayers = () => {
    for (const [id, visibility] of Object.entries(layerVisibility(pendingLayers.capa, pendingLayers.zbs))) {
      if (map.getLayer(id) && map.getLayoutProperty(id, "visibility") !== visibility) map.setLayoutProperty(id, "visibility", visibility);
    }
  };
  map.on("styledata", () => {
    applySelection();
    applyLayers();
  });

  return {
    setLayers(capa, zbs) {
      pendingLayers = { capa, zbs };
      if (map.isStyleLoaded()) applyLayers();
    },
    setSelection(selection) {
      pendingSelection = selection;
      if (map.isStyleLoaded()) applySelection();
    },
    fitBbox(bbox, duration) {
      map.fitBounds(bbox, { padding: 40, maxZoom: 14, duration, essential: false });
    },
    zoomBy(delta, duration) {
      map.easeTo({ zoom: map.getZoom() + delta, duration: duration ? EASE_MS : 0 });
    },
    resetView(duration) {
      map.fitBounds(REGION_BOUNDS, { duration });
    },
    destroy() {
      map.remove();
    },
  };
}
