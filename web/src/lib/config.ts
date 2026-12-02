/** Data version and URLs, fixed at build time by next.config.ts. FROZEN contract (stage 3 T3). */

export const DATA_VERSION: string = process.env.NEXT_PUBLIC_DATA_VERSION ?? "fixture-28035-28007-v3";
export const DATA_BASE_URL: string = (process.env.NEXT_PUBLIC_DATA_BASE_URL ?? "/data").replace(/\/$/, "");
/** PMTiles basemap URL, or "" when no basemap is available (the map then shows boundaries only). */
export const BASEMAP_URL: string = process.env.NEXT_PUBLIC_BASEMAP_URL ?? "";
/** Glyph URL template for basemap labels (`{fontstack}/{range}.pbf`), or "" (labels omitted). */
export const GLYPHS_URL: string = process.env.NEXT_PUBLIC_GLYPHS_URL ?? "";

/** URL of a file inside the pinned data version, e.g. ``dataUrl("tiles/indicators.pmtiles")``. */
export function dataUrl(relative: string): string {
  return `${DATA_BASE_URL}/${DATA_VERSION}/${relative.replace(/^\//, "")}`;
}
