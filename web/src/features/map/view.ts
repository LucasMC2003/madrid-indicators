/** Pure helpers of the map view: URL state, click picking, tooltip text, camera timing. */
import mapCopy from "@/copy/es/map.json";
import { fill } from "@/copy/fill";
import { classOf } from "@/lib/classes";
import { formatIndicator, formatInteger, NO_DATA } from "@/lib/format";
import { POPULATION_BANDS } from "@/lib/tokens";
import {
  isValidSelection,
  parseMapUrlState,
  serializeMapUrlState,
  type Layer,
  type MapUrlState,
  type Selection,
} from "@/lib/url-state";
import type { IndicatorBreaks } from "./style";

const copy = { map: mapCopy };

export const FLY_DURATION_MS = 600;
export const SECTION_PICK_MINZOOM = 11;

/** Query string (no `?`) with some map state replaced; the rest is kept, through the frozen URL contract. */
export function queryWith(search: string, patch: Partial<Omit<MapUrlState, "sel">>): string {
  return serializeMapUrlState({ ...parseMapUrlState(search), ...patch });
}

export interface PickedFeature {
  layer: string;
  properties: Record<string, unknown>;
}

function selectionOf(feature: PickedFeature): Selection | null {
  const p = feature.properties;
  const candidates: Record<string, [Selection["kind"], unknown]> = {
    facilities: ["hospital", p.facility_id],
    sections: ["seccion", p.section_id],
    municipalities: ["municipio", p.cmun],
    zbs: ["zbs", p.zbs_code],
  };
  const candidate = candidates[feature.layer];
  if (!candidate) return null;
  const [kind, id] = candidate;
  return typeof id === "string" && isValidSelection(kind, id) ? { kind, id } : null;
}

/** What a click selects: a hospital, else a section (from zoom 11), else the municipality. */
export function pickSelection(features: PickedFeature[], zoom: number): Selection | null {
  const order = zoom >= SECTION_PICK_MINZOOM ? ["facilities", "sections", "municipalities"] : ["facilities", "municipalities"];
  for (const layer of order) {
    for (const feature of features.filter((f) => f.layer === layer)) {
      const selection = selectionOf(feature);
      if (selection) return selection;
    }
  }
  return null;
}

export interface Tooltip {
  title: string;
  value: string;
  detail: string;
}

const text = copy.map.tooltip;

function indicatorTooltip(p: Record<string, unknown>, field: "e2sfca" | "two_sfca", breaks: IndicatorBreaks): Tooltip {
  const title = p.section_id ? `${String(p.municipality ?? "")} · sección ${String(p.section_id)}` : String(p.name ?? "");
  const value = typeof p[field] === "number" ? (p[field] as number) : null;
  const fieldBreaks = breaks[field];
  const cls = fieldBreaks ? classOf(value, fieldBreaks) : null;
  return {
    title,
    value: formatIndicator(value),
    detail: cls && fieldBreaks ? fill(text.class, { n: cls, k: fieldBreaks.upper.length }) : "",
  };
}

export function tooltipFor(feature: PickedFeature, capa: Layer, breaks: IndicatorBreaks): Tooltip {
  const p = feature.properties;
  if (feature.layer === "facilities") {
    const beds = typeof p.beds === "number" ? p.beds : null;
    return {
      title: String(p.name ?? ""),
      value: beds === null ? text.noBeds : fill(text.beds, { beds: formatInteger(beds) }),
      detail: "",
    };
  }
  if (feature.layer === "grid_250m") {
    const band = POPULATION_BANDS.find((b) => b.band === p.band);
    return { title: copy.map.legend.population, value: band ? fill(text.band, { band: band.label }) : NO_DATA, detail: "" };
  }
  return indicatorTooltip(p, capa === "two_sfca" ? "two_sfca" : "e2sfca", breaks);
}

export function cameraDuration(reducedMotion: boolean): number {
  return reducedMotion ? 0 : FLY_DURATION_MS;
}
