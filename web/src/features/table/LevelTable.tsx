"use client";
/** One level of the data table: sortable headers, filter, pagination (50 rows per page) and live count. */
import { useMemo, useState } from "react";
import Link from "next/link";
import commonCopy from "@/copy/es/common.json";
import tableCopy from "@/copy/es/table.json";
import { fill } from "@/copy/fill";
import { fetchTable, useData } from "@/lib/data/client";
import { NO_DATA } from "@/lib/format";
import { sequentialPalette } from "@/lib/tokens";
import type { TableLevel, TableUrlState } from "@/lib/url-state";
import {
  COLUMNS,
  filterRows,
  formatCell,
  isNumeric,
  nextSort,
  paginate,
  rowClass,
  rowKey,
  rowLink,
  sortRows,
  statusText,
  TABLE_FILE,
  type BreaksByField,
  type ColumnDef,
  type Row,
} from "./table-model";

const copy = { common: commonCopy, table: tableCopy };

const text = copy.table;
const states = copy.common.states;

interface Props {
  level: TableLevel;
  state: TableUrlState;
  setState: (next: TableUrlState) => void;
  query: string;
  breaks: BreaksByField;
}

const link = "text-primary underline underline-offset-2 hover:text-primary-hover";

function SortHeader({ column, state, onSort }: { column: ColumnDef; state: TableUrlState; onSort: () => void }) {
  const active = state.orden === column.key;
  const align = isNumeric(column) ? "text-right" : "text-left";
  const sticky = column.isRowHeader ? "sticky left-0 z-10 bg-card" : "";
  if (!column.sortable) {
    return (
      <th scope="col" className={`px-2 py-2 align-bottom font-semibold ${align} ${sticky}`}>
        {column.label}
      </th>
    );
  }
  const glyph = active ? (state.dir === "asc" ? "▲" : "▼") : "⇅";
  return (
    <th
      scope="col"
      aria-sort={active ? (state.dir === "asc" ? "ascending" : "descending") : "none"}
      className={`px-1 py-1 align-bottom ${align} ${sticky} ${active ? "bg-accent" : ""}`}
    >
      <button
        type="button"
        onClick={onSort}
        className={`inline-flex min-h-10 items-center gap-1 rounded-md px-1 font-semibold hover:bg-muted ${isNumeric(column) ? "flex-row-reverse text-right" : ""}`}
      >
        <span>{column.label}</span>
        <span aria-hidden="true" className={active ? "text-primary" : "text-muted-foreground"}>
          {glyph}
        </span>
      </button>
    </th>
  );
}

function Cell({ row, column, level, breaks }: { row: Row; column: ColumnDef; level: TableLevel; breaks: BreaksByField }) {
  const value = formatCell(row, column, breaks);
  const missing = value === NO_DATA;
  const numeric = isNumeric(column);
  const base = `px-2 py-2 whitespace-nowrap ${numeric ? "text-right tabular" : ""} ${column.kind === "code" ? "font-mono" : ""} ${missing ? "text-muted-foreground" : ""}`;
  if (column.isRowHeader) {
    const href = rowLink(level, row);
    return (
      <th scope="row" className={`${base} sticky left-0 z-10 bg-card text-left font-normal`}>
        {level === "municipios" ? (
          <Link href={href} className={link}>
            {value}
          </Link>
        ) : (
          <a href={href} className={link}>
            {value}
          </a>
        )}
      </th>
    );
  }
  if (column.kind === "class") {
    const cls = rowClass(row, column, breaks);
    return (
      <td className={base}>
        {cls ? (
          <span className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="inline-block h-3 w-4 border border-input"
              style={{ backgroundColor: sequentialPalette(cls.k)[cls.n - 1] }}
            />
            {value}
          </span>
        ) : (
          value
        )}
      </td>
    );
  }
  return <td className={base}>{value}</td>;
}

export function LevelTable({ level, state, setState, query, breaks }: Props) {
  const data = useData(() => fetchTable(TABLE_FILE[level]), `table:${level}`);
  const [pageState, setPageState] = useState({ key: "", page: 0 });
  const columns = COLUMNS[level];
  const sortColumn = columns.find((c) => c.sortable && c.key === state.orden);
  const pageKey = `${level}|${state.orden}|${state.dir}|${query}`;
  const requestedPage = pageState.key === pageKey ? pageState.page : 0;

  const rows = data.status === "ready" ? data.data : null;
  const prepared = useMemo(
    () => (rows ? sortRows(filterRows(rows, query, level), sortColumn, state.dir) : []),
    [rows, query, level, sortColumn, state.dir],
  );
  const page = paginate(prepared, requestedPage);
  const isFirst = page.page === 0;
  const isLast = page.page >= page.pageCount - 1;
  const levelName = text.levels[level];
  const caption = fill(text.caption, { level: levelName });

  if (data.status === "loading") {
    return (
      // Reserves a screen of height, kept by the loaded table below, so the footer never moves when the CSV arrives.
      <p aria-busy="true" className="min-h-dvh py-6 text-muted-foreground">
        {states.loading}
      </p>
    );
  }
  if (data.status === "error") {
    return (
      <div role="alert" className="space-y-2 rounded-md border border-destructive p-3 text-destructive">
        <p>{states.error}</p>
        <button
          type="button"
          onClick={data.retry}
          className="min-h-10 rounded-md border border-input bg-card px-3 font-medium text-foreground hover:bg-muted"
        >
          {states.retry}
        </button>
      </div>
    );
  }

  const goTo = (target: number) => setPageState({ key: pageKey, page: target });
  return (
    // min-h-dvh like the loading state: a short table (a few municipalities, a narrow filter) must not pull the
    // footer up when it replaces the placeholder (CLS; Lighthouse CI measured 0.36 on the fixture's /datos/).
    <div className="min-h-dvh space-y-3">
      <p data-testid="row-count" aria-live="polite" role="status" className="text-sm">
        {statusText(level, { total: prepared.length, start: page.start, end: page.end }, sortColumn, state.dir)}
      </p>
      <p className="text-sm text-muted-foreground sm:hidden">{text.scrollHint}</p>
      <div
        role="region"
        aria-label={fill(text.regionLabel, { level: levelName })}
        tabIndex={0}
        className="max-w-full overflow-x-auto rounded-md border bg-card"
      >
        <table className="w-full border-collapse text-sm [&_tbody_tr]:border-t">
          <caption className="px-2 py-2 text-left font-semibold">{caption}</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <SortHeader
                  key={column.key}
                  column={column}
                  state={state}
                  onSort={() => setState(nextSort(state, column.key))}
                />
              ))}
            </tr>
          </thead>
          <tbody>
            {page.rows.length ? (
              page.rows.map((row) => (
                <tr key={rowKey(level, row)}>
                  {columns.map((column) => (
                    <Cell key={column.key} row={row} column={column} level={level} breaks={breaks} />
                  ))}
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={columns.length} className="px-2 py-6 text-left">
                  {fill(text.noResults, { query: query.trim() })}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {page.pageCount > 1 ? (
        <nav aria-label={text.pagination.label} className="flex flex-wrap items-center gap-3 text-sm">
          <button
            type="button"
            // aria-disabled, not disabled: a disabled button drops keyboard focus to <body> (WCAG 2.4.3).
            aria-disabled={isFirst}
            onClick={() => !isFirst && goTo(page.page - 1)}
            className="min-h-10 rounded-md border border-input bg-card px-3 font-medium hover:bg-muted aria-disabled:cursor-not-allowed aria-disabled:bg-muted aria-disabled:text-muted-foreground"
          >
            {text.pagination.previous}
          </button>
          <span className="tabular">{fill(text.pagination.page, { page: page.page + 1, pages: page.pageCount })}</span>
          <button
            type="button"
            aria-disabled={isLast}
            onClick={() => !isLast && goTo(page.page + 1)}
            className="min-h-10 rounded-md border border-input bg-card px-3 font-medium hover:bg-muted aria-disabled:cursor-not-allowed aria-disabled:bg-muted aria-disabled:text-muted-foreground"
          >
            {text.pagination.next}
          </button>
        </nav>
      ) : null}
    </div>
  );
}
