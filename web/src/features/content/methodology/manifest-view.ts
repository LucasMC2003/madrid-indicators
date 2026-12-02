/** Pure view helpers that turn manifest fields into Spanish display rows (no hard-coded values). */
import contentCopy from "@/copy/es/content.json";
import { fill } from "@/copy/fill";
import { formatDistance, formatInteger } from "@/lib/format";
import type { Manifest } from "@/types/generated/manifest";

const copy = { content: contentCopy };

const text = copy.content.methodology.sections;

type Scalar = number | string;

const DISTANCE_KEYS = new Set(["d0_m", "beta_m"]);

function translate(value: Scalar, table: Record<string, string>): string {
  return typeof value === "string" ? (table[value] ?? value) : formatInteger(value);
}

export interface ParameterRow {
  key: string;
  label: string;
  value: string;
}

/** One row per entry of ``manifest.parameters``, known keys labelled in Spanish, unknown keys shown as is. */
export function parameterRows(parameters: Manifest["parameters"]): ParameterRow[] {
  const labels: Record<string, string> = text.parameters.labels;
  return Object.entries(parameters).map(([key, raw]) => ({
    key,
    label: labels[key] ?? key,
    value: DISTANCE_KEYS.has(key) && typeof raw === "number" ? formatDistance(raw) : translate(raw, text.parameters.values),
  }));
}

/** Disclosure rules filled with the values of ``manifest.disclosure``; rules whose key is absent are skipped. */
export function disclosureRules(disclosure: Manifest["disclosure"]): string[] {
  const templates: Record<string, string> = text.limits.disclosure;
  return Object.entries(templates)
    .filter(([key]) => key in disclosure)
    .map(([key, template]) => fill(template, { [key]: translate(disclosure[key], text.limits.complementaryValues) }));
}

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/;

/** ``2025-01-17`` → ``17-01-2025`` (the format of the attribution texts); other values unchanged. */
export function formatDataDate(value: string): string {
  const match = ISO_DATE.exec(value);
  return match ? `${match[3]}-${match[2]}-${match[1]}` : value;
}

/** Which ``data_dates`` keys belong to each attribution source. */
const SOURCE_DATES: Record<string, readonly string[]> = {
  INE: ["censo", "padron"],
  Catastro: ["catastro"],
  "Comunidad de Madrid": ["boundaries", "zbs"],
  "Ministerio de Sanidad": ["cnh"],
};

export function sourceDates(source: string, dates: Manifest["data_dates"]): string[] {
  const labels: Record<string, string> = text.sources.dateLabels;
  return (SOURCE_DATES[source] ?? [])
    .filter((key) => dates[key] !== undefined)
    .map((key) => `${labels[key] ?? key}: ${formatDataDate(dates[key])}`);
}

const KILOBYTE = 1000;
const kilobytes = new Intl.NumberFormat("es-ES", { useGrouping: "always", minimumFractionDigits: 1, maximumFractionDigits: 1 });

export function formatBytes(bytes: number): string {
  return bytes < KILOBYTE ? `${formatInteger(bytes)} B` : `${kilobytes.format(bytes / KILOBYTE)} kB`;
}

export function csvFiles(files: Manifest["files"]): Manifest["files"] {
  return files.filter((file) => file.path.startsWith("tables/") && file.path.endsWith(".csv"));
}
