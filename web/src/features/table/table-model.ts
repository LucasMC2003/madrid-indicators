/** Pure helpers of the data table (columns, sorting, filtering, pagination, formatting). */
import tableCopy from "@/copy/es/table.json";
import { fill } from "@/copy/fill";
import { classOf, type Breaks } from "@/lib/classes";
import type { TableName } from "@/lib/data/client";
import { formatDistance, formatIndicator, formatInteger, formatPercent, NO_DATA } from "@/lib/format";
import type { TableLevel, TableUrlState } from "@/lib/url-state";

const copy = { table: tableCopy };

export type Row = Record<string, string>;
export type CellKind = "code" | "text" | "integer" | "indicator" | "percent" | "distance" | "class";

export interface ColumnDef {
  key: string;
  label: string;
  kind: CellKind;
  sortable: boolean;
  /** Indicator field a `class` column derives from. */
  field?: string;
  /** The column that names the row and links to it (first column, sticky). */
  isRowHeader?: boolean;
}

export const PAGE_SIZE = 50;

export const TABLE_FILE: Record<TableLevel, TableName> = {
  municipios: "municipalities",
  secciones: "sections",
  zbs: "zbs",
};

const labels = copy.table.columns;
const col = (key: keyof typeof labels, kind: CellKind, extra: Partial<ColumnDef> = {}): ColumnDef => ({
  key,
  label: labels[key],
  kind,
  sortable: kind !== "class",
  ...extra,
});
const classColumn = col("e2sfca_class", "class", { field: "e2sfca" });

export const COLUMNS: Record<TableLevel, ColumnDef[]> = {
  municipios: [
    { ...col("municipio", "text", { isRowHeader: true }), key: "name" },
    col("cmun", "code"),
    col("e2sfca", "indicator"),
    classColumn,
    col("two_sfca", "indicator"),
    col("rank_region", "integer"),
    col("population_censo_2021", "integer"),
    col("population_padron_2024", "integer"),
    col("share_supply_outside_municipality", "percent"),
    col("n_hospitals", "integer"),
  ],
  secciones: [
    col("section_id", "code", { isRowHeader: true }),
    col("municipality", "text"),
    col("zbs_code", "code"),
    col("e2sfca", "indicator"),
    classColumn,
    col("two_sfca", "indicator"),
    col("rank_region", "integer"),
    col("rank_municipality", "integer"),
    col("population", "integer"),
    col("share_supply_outside_municipality", "percent"),
    col("nearest_hospital_m", "distance"),
  ],
  zbs: [
    { ...col("zbs_name", "text", { isRowHeader: true }), key: "name" },
    col("zbs_code", "code"),
    col("e2sfca", "indicator"),
    classColumn,
    col("two_sfca", "indicator"),
    col("rank_region", "integer"),
    col("population_est", "integer"),
    col("population_padron_2019", "integer"),
    col("share_supply_outside_municipality", "percent"),
  ],
};

const NUMERIC: ReadonlySet<CellKind> = new Set(["integer", "indicator", "percent", "distance", "class"]);
export const isNumeric = (column: ColumnDef) => NUMERIC.has(column.kind);

export function parseNumber(raw: string | undefined): number | null {
  if (raw === undefined || raw.trim() === "") return null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : null;
}

const collator = new Intl.Collator("es", { sensitivity: "base", numeric: true });

/** New array sorted by ``column``; missing values always last; stable. Without a column: file order. */
export function sortRows<T extends Row>(rows: readonly T[], column: ColumnDef | undefined, dir: "asc" | "desc"): T[] {
  if (!column) return [...rows];
  const sign = dir === "asc" ? 1 : -1;
  const numeric = isNumeric(column);
  return [...rows].sort((a, b) => {
    const [x, y] = [a[column.key] ?? "", b[column.key] ?? ""];
    if (numeric) {
      const [nx, ny] = [parseNumber(x), parseNumber(y)];
      if (nx === null || ny === null) return nx === ny ? 0 : nx === null ? 1 : -1;
      return (nx - ny) * sign;
    }
    if (!x || !y) return x === y ? 0 : !x ? 1 : -1;
    return collator.compare(x, y) * sign;
  });
}

const SEARCH_FIELDS: Record<TableLevel, string[]> = {
  municipios: ["name", "cmun"],
  secciones: ["section_id", "municipality", "cmun", "zbs_code"],
  zbs: ["name", "zbs_code", "cmuns"],
};

export const normalise = (text: string) =>
  text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .trim();

/** Rows whose name or code contains the query (case- and accent-insensitive). */
export function filterRows<T extends Row>(rows: readonly T[], query: string, level: TableLevel): T[] {
  const needle = normalise(query);
  if (!needle) return [...rows];
  const fields = SEARCH_FIELDS[level];
  return rows.filter((row) => fields.some((field) => normalise(row[field] ?? "").includes(needle)));
}

export interface Page<T> {
  rows: T[];
  /** 0-based page after clamping. */
  page: number;
  pageCount: number;
  /** 1-based first and last row shown (0 when empty). */
  start: number;
  end: number;
}

export function paginate<T>(rows: readonly T[], page: number, size: number = PAGE_SIZE): Page<T> {
  const pageCount = Math.max(1, Math.ceil(rows.length / size));
  const current = Math.min(Math.max(0, page), pageCount - 1);
  const slice = rows.slice(current * size, (current + 1) * size);
  const start = slice.length ? current * size + 1 : 0;
  return { rows: slice, page: current, pageCount, start, end: start ? start + slice.length - 1 : 0 };
}

export type BreaksByField = Record<string, Breaks>;

/** Class number of a row (null without value or breaks). */
export function rowClass(row: Row, column: ColumnDef, breaks: BreaksByField): { n: number; k: number } | null {
  const field = column.field ?? column.key;
  const fieldBreaks = breaks[field];
  if (!fieldBreaks) return null;
  const n = classOf(parseNumber(row[field]), fieldBreaks);
  return n === null ? null : { n, k: fieldBreaks.upper.length };
}

export function formatCell(row: Row, column: ColumnDef, breaks: BreaksByField): string {
  const raw = row[column.key] ?? "";
  switch (column.kind) {
    case "code":
    case "text":
      return raw || NO_DATA;
    case "integer":
      return formatInteger(parseNumber(raw));
    case "indicator":
      return formatIndicator(parseNumber(raw));
    case "percent":
      return formatPercent(parseNumber(raw));
    case "distance":
      return formatDistance(parseNumber(raw));
    case "class": {
      const value = rowClass(row, column, breaks);
      return value ? `${value.n} de ${value.k}` : NO_DATA;
    }
  }
}

/** Header click: a new column sorts ascending; the same column toggles the direction. */
export function nextSort(state: TableUrlState, key: string): TableUrlState {
  if (state.orden !== key) return { ...state, orden: key, dir: "asc" };
  return { ...state, dir: state.dir === "asc" ? "desc" : "asc" };
}

export function rowLink(level: TableLevel, row: Row): string {
  if (level === "municipios") return `/municipio/${row.cmun}/`;
  if (level === "secciones") return `/?sel=seccion:${row.section_id}`;
  return `/?sel=zbs:${row.zbs_code}`;
}

export const rowKey = (level: TableLevel, row: Row) =>
  level === "municipios" ? row.cmun : level === "secciones" ? row.section_id : row.zbs_code;

const oneDecimal = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 1 });

/** File size for the download button: "681 B", "14 kB", "1,2 MB". */
export function formatBytes(bytes: number): string {
  if (bytes < 1000) return `${bytes} B`;
  if (bytes < 1_000_000) return `${Math.round(bytes / 1000)} kB`;
  return `${oneDecimal.format(bytes / 1_000_000)} MB`;
}

/** Live-region text: "120 secciones · mostrando 51–100 · ordenado por …, de mayor a menor". */
export function statusText(
  level: TableLevel,
  range: { total: number; start: number; end: number },
  sort: ColumnDef | undefined,
  dir: "asc" | "desc",
): string {
  const t = copy.table;
  const unit = range.total === 1 ? t.units[level].one : t.units[level].other;
  const parts = [fill(t.count, { n: formatInteger(range.total), unit })];
  const partial = range.total > 0 && !(range.start === 1 && range.end === range.total);
  if (partial) parts.push(fill(t.range, { start: formatInteger(range.start), end: formatInteger(range.end) }));
  if (sort) parts.push(fill(t.sortedBy, { column: sort.label, direction: t[dir] }));
  return parts.join(" · ");
}
