"use client";
/** Interactive part of `/datos/`: level tabs, text filter, CSV link and the paginated table. */
import { useState } from "react";
import { Download } from "lucide-react";
import Link from "next/link";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import tableCopy from "@/copy/es/table.json";
import { fill } from "@/copy/fill";
import { tableUrl } from "@/lib/data/client";
import { TABLE_LEVELS, type TableLevel } from "@/lib/url-state";
import { LevelTable } from "./LevelTable";
import { formatBytes, TABLE_FILE, type BreaksByField } from "./table-model";
import { useTableUrlState } from "./useTableUrlState";

const copy = { table: tableCopy };

const text = copy.table;

interface Props {
  breaks: BreaksByField;
  /** Published file sizes by path ("tables/zbs.csv" → bytes). */
  sizes: Record<string, number>;
}

export function DataTableClient({ breaks, sizes }: Props) {
  const [state, setState] = useTableUrlState();
  const [query, setQuery] = useState("");
  const file = TABLE_FILE[state.nivel];
  const bytes = sizes[`tables/${file}.csv`];
  const levelName = text.levels[state.nivel];

  return (
    <Tabs
      value={state.nivel}
      onValueChange={(value) => setState({ nivel: value as TableLevel, orden: null, dir: "asc" })}
      className="gap-4"
    >
      <TabsList
        aria-label={text.levels.label}
        className="h-auto! w-full flex-wrap justify-start gap-1 bg-transparent p-0 sm:w-fit"
      >
        {TABLE_LEVELS.map((level) => (
          <TabsTrigger
            key={level}
            value={level}
            className="min-h-10 flex-none rounded-md border-input! bg-card px-3 text-foreground! data-[state=active]:border-b-[3px]! data-[state=active]:border-b-primary! data-[state=active]:bg-accent! data-[state=active]:font-semibold"
          >
            {text.levels[level]}
          </TabsTrigger>
        ))}
      </TabsList>

      <div className="flex flex-wrap items-end gap-3">
        <div className="flex min-w-0 flex-1 flex-col gap-1 sm:max-w-sm">
          <label htmlFor="table-filter" className="text-sm font-semibold">
            {text.filter.label}
          </label>
          <input
            id="table-filter"
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={text.filter.placeholder}
            autoComplete="off"
            className="min-h-10 w-full rounded-md border border-input bg-card px-3 text-base"
          />
        </div>
        <a
          href={tableUrl(file)}
          download
          className="inline-flex min-h-10 items-center gap-2 rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground hover:bg-primary-hover"
        >
          <Download aria-hidden="true" className="size-4" strokeWidth={1.75} />
          {fill(text.csv, { level: levelName })}
          {bytes ? ` · ${formatBytes(bytes)}` : ""}
        </a>
        <Link href="/metodologia/" className="min-h-10 py-2 text-sm text-primary underline underline-offset-2">
          {text.dictionary}
        </Link>
      </div>

      {TABLE_LEVELS.map((level) => (
        <TabsContent key={level} value={level} className="min-w-0">
          {level === state.nivel ? (
            <LevelTable level={level} state={state} setState={setState} query={query} breaks={breaks} />
          ) : null}
        </TabsContent>
      ))}
    </Tabs>
  );
}
