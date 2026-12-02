/**
 * URL state of the map (`/`) and table (`/datos/`) pages. FROZEN contract (stage 3 T3): T4-T6 read and write
 * state only through these functions so links stay stable.
 *
 * Map:   ?capa=e2sfca|two_sfca|poblacion&zbs=1&sel=<kind>:<id>&z=<zoom>&lat=<lat>&lon=<lon>
 * Table: ?nivel=municipios|secciones|zbs&orden=<column>&dir=asc|desc
 */

export const LAYERS = ["e2sfca", "two_sfca", "poblacion"] as const;
export type Layer = (typeof LAYERS)[number];

export const SELECTION_KINDS = ["municipio", "seccion", "zbs", "hospital"] as const;
export type SelectionKind = (typeof SELECTION_KINDS)[number];

export interface Selection {
  kind: SelectionKind;
  id: string;
}

export interface MapView {
  z: number;
  lat: number;
  lon: number;
}

export interface MapUrlState {
  capa: Layer;
  zbs: boolean;
  sel: Selection | null;
  view: MapView | null;
}

export const DEFAULT_MAP_STATE: MapUrlState = { capa: "e2sfca", zbs: false, sel: null, view: null };

const ID_PATTERNS: Record<SelectionKind, RegExp> = {
  municipio: /^28\d{3}$/,
  seccion: /^28\d{8}$/,
  zbs: /^\d{3}$/,
  hospital: /^hospital:[\w:.-]+$/,
};

export function isValidSelection(kind: string, id: string): kind is SelectionKind {
  return (SELECTION_KINDS as readonly string[]).includes(kind) && ID_PATTERNS[kind as SelectionKind].test(id);
}

function params(query: string | URLSearchParams): URLSearchParams {
  return typeof query === "string" ? new URLSearchParams(query.replace(/^\?/, "")) : query;
}

function parseSelection(raw: string | null): Selection | null {
  if (!raw) return null;
  const colon = raw.indexOf(":");
  if (colon < 0) return null;
  const kind = raw.slice(0, colon);
  const id = raw.slice(colon + 1);
  return isValidSelection(kind, id) ? { kind, id } : null;
}

function parseView(p: URLSearchParams): MapView | null {
  const [z, lat, lon] = ["z", "lat", "lon"].map((k) => Number(p.get(k) ?? Number.NaN));
  const ok = Number.isFinite(z) && Number.isFinite(lat) && Number.isFinite(lon);
  if (!ok || z < 0 || z > 22 || Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;
  return { z, lat, lon };
}

const round = (value: number, decimals: number) => Number(value.toFixed(decimals));

export function parseMapUrlState(query: string | URLSearchParams): MapUrlState {
  const p = params(query);
  const capa = p.get("capa");
  return {
    capa: (LAYERS as readonly string[]).includes(capa ?? "") ? (capa as Layer) : DEFAULT_MAP_STATE.capa,
    zbs: p.get("zbs") === "1",
    sel: parseSelection(p.get("sel")),
    view: parseView(p),
  };
}

/** Canonical query string (no leading `?`), defaults omitted, coordinates rounded to 5 decimals. */
export function serializeMapUrlState(state: MapUrlState): string {
  const p = new URLSearchParams();
  if (state.capa !== DEFAULT_MAP_STATE.capa) p.set("capa", state.capa);
  if (state.zbs) p.set("zbs", "1");
  if (state.sel) p.set("sel", `${state.sel.kind}:${state.sel.id}`);
  if (state.view) {
    p.set("z", String(round(state.view.z, 2)));
    p.set("lat", String(round(state.view.lat, 5)));
    p.set("lon", String(round(state.view.lon, 5)));
  }
  return p.toString();
}

export const TABLE_LEVELS = ["municipios", "secciones", "zbs"] as const;
export type TableLevel = (typeof TABLE_LEVELS)[number];

export interface TableUrlState {
  nivel: TableLevel;
  orden: string | null;
  dir: "asc" | "desc";
}

export const DEFAULT_TABLE_STATE: TableUrlState = { nivel: "municipios", orden: null, dir: "asc" };

export function parseTableUrlState(query: string | URLSearchParams): TableUrlState {
  const p = params(query);
  const nivel = p.get("nivel");
  const orden = p.get("orden");
  return {
    nivel: (TABLE_LEVELS as readonly string[]).includes(nivel ?? "") ? (nivel as TableLevel) : "municipios",
    orden: orden && /^[a-z0-9_]+$/.test(orden) ? orden : null,
    dir: p.get("dir") === "desc" ? "desc" : "asc",
  };
}

export function serializeTableUrlState(state: TableUrlState): string {
  const p = new URLSearchParams();
  if (state.nivel !== DEFAULT_TABLE_STATE.nivel) p.set("nivel", state.nivel);
  if (state.orden) p.set("orden", state.orden);
  if (state.dir !== DEFAULT_TABLE_STATE.dir) p.set("dir", state.dir);
  return p.toString();
}
