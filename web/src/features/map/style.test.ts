import type { LayerSpecification } from "maplibre-gl";
import { describe, expect, it } from "vitest";
import { TOKENS, sequentialPalette } from "@/lib/tokens";
import {
  INDICATOR_SOURCE,
  buildOverlayLayers,
  buildStyle,
  hospitalIconExpression,
  indicatorFillColor,
  layerVisibility,
  populationFillColor,
  selectionFilters,
  splitBasemapLayers,
} from "./style";

const BREAKS5 = { min: 0, upper: [6.022, 10.684, 18.806, 31.743, 52.337] };
const BREAKS3 = { min: 0, upper: [1, 2, 3] };
const byId = (layers: LayerSpecification[], id: string) => layers.find((l) => l.id === id);

describe("indicatorFillColor", () => {
  it("assigns each class its cividis colour with inclusive upper bounds", () => {
    const palette = sequentialPalette(5);
    expect(indicatorFillColor("e2sfca", BREAKS5)).toEqual([
      "case",
      ["<=", ["to-number", ["get", "e2sfca"]], 6.022],
      palette[0],
      ["<=", ["to-number", ["get", "e2sfca"]], 10.684],
      palette[1],
      ["<=", ["to-number", ["get", "e2sfca"]], 18.806],
      palette[2],
      ["<=", ["to-number", ["get", "e2sfca"]], 31.743],
      palette[3],
      palette[4],
    ]);
  });

  it("uses a shorter palette when the manifest has fewer than 5 classes", () => {
    const expression = indicatorFillColor("two_sfca", BREAKS3) as unknown[];
    const palette = sequentialPalette(3);
    expect(expression.at(-1)).toBe(palette[2]);
    expect(expression[2]).toBe(palette[0]);
    expect(expression).toHaveLength(6);
  });

  it("returns a single colour for one class", () => {
    expect(indicatorFillColor("e2sfca", { min: 0, upper: [4] })).toBe(sequentialPalette(1)[0]);
  });
});

describe("populationFillColor", () => {
  it("matches each published band to its viridis token", () => {
    const expression = populationFillColor() as unknown[];
    expect(expression.slice(0, 2)).toEqual(["match", ["get", "band"]]);
    expect(expression).toContain("1000+");
    expect(expression[expression.indexOf("10-49") + 1]).toBe(TOKENS["pop-1"]);
    expect(expression[expression.indexOf("1000+") + 1]).toBe(TOKENS["pop-6"]);
  });
});

describe("hospitalIconExpression", () => {
  it("sizes by beds and uses the outline icon when beds are missing", () => {
    expect(hospitalIconExpression()).toEqual([
      "case",
      ["!=", ["typeof", ["get", "beds"]], "number"],
      "hospital-none",
      ["<", ["get", "beds"], 200],
      "hospital-s",
      ["<", ["get", "beds"], 500],
      "hospital-m",
      "hospital-l",
    ]);
  });
});

describe("buildOverlayLayers", () => {
  const layers = buildOverlayLayers({ breaks: { e2sfca: BREAKS5, two_sfca: BREAKS3 }, capa: "e2sfca", zbs: false });

  it("draws fills, then boundaries, then hospitals", () => {
    const ids = layers.map((l) => l.id);
    expect(ids.indexOf("e2sfca-fill")).toBeLessThan(ids.indexOf("municipalities-core"));
    expect(ids.indexOf("poblacion-fill")).toBeLessThan(ids.indexOf("sections-casing"));
    expect(ids.indexOf("municipalities-core")).toBeLessThan(ids.indexOf("hospitals"));
    expect(ids.at(-1)).toBe("hospitals");
  });

  it("reads every layer from the indicators source and the right source layer", () => {
    for (const layer of layers) expect((layer as { source: string }).source).toBe(INDICATOR_SOURCE);
    expect((byId(layers, "e2sfca-fill") as { "source-layer": string })["source-layer"]).toBe("sections");
    expect((byId(layers, "poblacion-fill") as { "source-layer": string })["source-layer"]).toBe("grid_250m");
    expect((byId(layers, "hospitals") as { "source-layer": string })["source-layer"]).toBe("facilities");
  });

  it("only fills sections with a numeric value and hatches the rest", () => {
    expect((byId(layers, "e2sfca-fill") as { filter: unknown }).filter).toEqual(["==", ["typeof", ["get", "e2sfca"]], "number"]);
    const hatch = byId(layers, "e2sfca-nodata") as { filter: unknown; paint: Record<string, unknown> };
    expect(hatch.filter).toEqual(["!=", ["typeof", ["get", "e2sfca"]], "number"]);
    expect(hatch.paint["fill-pattern"]).toBe("nodata-hatch");
  });

  it("draws boundaries as two strokes: white casing under an ink core", () => {
    const casing = byId(layers, "municipalities-casing") as { paint: Record<string, unknown> };
    const core = byId(layers, "municipalities-core") as { paint: Record<string, unknown> };
    expect(casing.paint).toMatchObject({ "line-color": TOKENS.white, "line-width": 4 });
    expect(core.paint).toMatchObject({ "line-color": TOKENS["ink-950"], "line-width": 2 });
    expect((byId(layers, "zbs-core") as { paint: Record<string, unknown> }).paint["line-dasharray"]).toEqual([4, 3]);
    expect(byId(layers, "sections-core")?.minzoom).toBe(11);
  });

  it("applies the initial visibility", () => {
    const visibility = (id: string) => (byId(layers, id) as { layout?: { visibility?: string } }).layout?.visibility;
    expect(visibility("e2sfca-fill")).toBe("visible");
    expect(visibility("two_sfca-fill")).toBe("none");
    expect(visibility("poblacion-fill")).toBe("none");
    expect(visibility("zbs-core")).toBe("none");
  });
});

describe("layerVisibility", () => {
  it("shows exactly one fill family per layer choice", () => {
    expect(layerVisibility("poblacion", true)).toMatchObject({
      "e2sfca-fill": "none",
      "e2sfca-nodata": "none",
      "two_sfca-fill": "none",
      "two_sfca-nodata": "none",
      "poblacion-fill": "visible",
      "zbs-casing": "visible",
      "zbs-core": "visible",
    });
    expect(layerVisibility("two_sfca", false)).toMatchObject({
      "two_sfca-fill": "visible",
      "two_sfca-nodata": "visible",
      "e2sfca-fill": "none",
      "zbs-core": "none",
    });
  });
});

describe("selectionFilters", () => {
  it("highlights only the selected feature of its kind", () => {
    const filters = selectionFilters({ kind: "seccion", id: "2800701001" });
    expect(filters["selected-seccion-core"]).toEqual(["==", ["get", "section_id"], "2800701001"]);
    expect(filters["selected-municipio-core"]).toEqual(["==", ["get", "cmun"], ""]);
    expect(filters["selected-hospital"]).toEqual(["==", ["get", "facility_id"], ""]);
  });

  it("clears every highlight without a selection", () => {
    for (const filter of Object.values(selectionFilters(null))) expect((filter as unknown[])[2]).toBe("");
  });
});

describe("splitBasemapLayers / buildStyle", () => {
  const basemap = [
    { id: "background", type: "background", paint: {} },
    { id: "earth", type: "fill", source: "basemap", "source-layer": "earth", paint: {} },
    { id: "roads_minor", type: "line", source: "basemap", "source-layer": "roads", paint: {} },
    { id: "places_locality", type: "symbol", source: "basemap", "source-layer": "places", layout: {} },
  ] as LayerSpecification[];

  it("keeps place names as halo labels and drops the other symbol layers", () => {
    const withRoadLabels = [...basemap, { id: "roads_labels_major", type: "symbol", source: "basemap", "source-layer": "roads", layout: {} }] as LayerSpecification[];
    const { labels } = splitBasemapLayers(withRoadLabels);
    expect(labels.map((l) => l.id)).toEqual(["places_locality"]);
    expect((labels[0] as { paint: Record<string, unknown> }).paint).toMatchObject({
      "text-color": TOKENS["ink-950"],
      "text-halo-color": "#FFFFFF",
      "text-halo-width": 1.5,
    });
  });

  it("serves glyphs next to the basemap and draws labels under the hospitals only when glyphs exist", () => {
    const overlays = buildOverlayLayers({ breaks: { e2sfca: BREAKS5 }, capa: "e2sfca", zbs: false });
    const labelled = buildStyle({ tilesUrl: "/t.pmtiles", basemapUrl: "/data/basemap/basemap.pmtiles", glyphsUrl: "/data/basemap/glyphs/{fontstack}/{range}.pbf", basemapLayers: basemap, overlays });
    expect(labelled.glyphs).toBe("/data/basemap/glyphs/{fontstack}/{range}.pbf");
    const ids = labelled.layers.map((l) => l.id);
    expect(ids.indexOf("places_locality")).toBeGreaterThan(ids.indexOf("sections-core"));
    expect(ids.indexOf("places_locality")).toBeLessThan(ids.indexOf("hospitals"));

    const unlabelled = buildStyle({ tilesUrl: "/t.pmtiles", basemapUrl: "/b.pmtiles", glyphsUrl: "", basemapLayers: basemap, overlays });
    expect(unlabelled.glyphs).toBeUndefined();
    expect(unlabelled.layers.some((l) => l.type === "symbol" && l.id.startsWith("places"))).toBe(false);
  });

  it("keeps areas below the choropleth and roads above it", () => {
    const { below, above } = splitBasemapLayers(basemap);
    expect(below.map((l) => l.id)).toEqual(["background", "earth"]);
    expect(above.map((l) => l.id)).toEqual(["roads_minor"]);
    expect((above[0] as { paint: Record<string, unknown> }).paint).toMatchObject({
      "line-color": TOKENS["map-road"],
      "line-opacity": 0.4,
    });
  });

  it("uses the pmtiles protocol and promotes ids, with a basemap only when configured", () => {
    const overlays = buildOverlayLayers({ breaks: { e2sfca: BREAKS5 }, capa: "e2sfca", zbs: false });
    const withBase = buildStyle({ tilesUrl: "/data/v/tiles/indicators.pmtiles", basemapUrl: "/b.pmtiles", glyphsUrl: "", basemapLayers: basemap, overlays });
    expect(withBase.sources[INDICATOR_SOURCE]).toMatchObject({
      type: "vector",
      url: "pmtiles:///data/v/tiles/indicators.pmtiles",
      promoteId: { sections: "section_id", municipalities: "cmun", zbs: "zbs_code", facilities: "facility_id" },
    });
    expect(withBase.sources.basemap).toMatchObject({
      url: "pmtiles:///b.pmtiles",
      attribution: "© OpenStreetMap contributors, Protomaps",
    });
    const ids = withBase.layers.map((l) => l.id);
    expect(ids.indexOf("earth")).toBeLessThan(ids.indexOf("e2sfca-fill"));
    expect(ids.indexOf("roads_minor")).toBeLessThan(ids.indexOf("sections-casing"));
    expect(ids.indexOf("roads_minor")).toBeGreaterThan(ids.indexOf("poblacion-fill"));

    const bare = buildStyle({ tilesUrl: "/t.pmtiles", basemapUrl: "", glyphsUrl: "", basemapLayers: [], overlays });
    expect(bare.sources.basemap).toBeUndefined();
    expect(bare.layers[0]).toMatchObject({ id: "land", type: "background", paint: { "background-color": TOKENS["map-land"] } });
  });
});
