"use client";
/** Combobox over the search index (ARIA 1.2 combobox + listbox): municipios, secciones censales, ZBS. */
import { SearchIcon } from "lucide-react";
import { useId, useMemo, useState, type KeyboardEvent } from "react";
import mapCopy from "@/copy/es/map.json";
import { fill } from "@/copy/fill";
import { fetchSearchIndex, useData } from "@/lib/data/client";
import type { SearchEntry } from "@/types/generated/search-index";
import { searchEntries } from "./search";

const copy = { map: mapCopy };

const text = copy.map.search;

export function SearchBox({ onPick, className }: { onPick: (entry: SearchEntry) => void; className?: string }) {
  const index = useData(fetchSearchIndex, "search");
  const id = useId();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const entries = index.status === "ready" ? index.data.entries : null;
  const results = useMemo(() => (entries ? searchEntries(entries, query) : []), [entries, query]);
  const showList = open && query.trim() !== "";
  const listId = `${id}-list`;
  const optionId = (i: number) => `${id}-opt-${i}`;

  const pick = (entry: SearchEntry) => {
    setQuery(entry.label);
    setOpen(false);
    onPick(entry);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setOpen(true);
      if (results.length) setActive((a) => (a + (event.key === "ArrowDown" ? 1 : results.length - 1)) % results.length);
    } else if (event.key === "Enter" && showList && results[active]) {
      event.preventDefault();
      pick(results[active]);
    } else if (event.key === "Escape") {
      if (showList) setOpen(false);
      else setQuery("");
    }
  };

  let status = "";
  if (showList && entries === null) status = text.loading;
  else if (showList && results.length === 0) status = fill(text.noResults, { q: query.trim() });
  else if (showList) status = fill(text.results, { n: results.length });

  return (
    <div className={`relative ${className ?? ""}`}>
      <label htmlFor={`${id}-input`} className="text-sm font-semibold">
        {text.label}
      </label>
      <div className="relative mt-1">
        <SearchIcon aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <input
          id={`${id}-input`}
          type="search"
          role="combobox"
          autoComplete="off"
          aria-autocomplete="list"
          aria-expanded={showList && results.length > 0}
          aria-controls={listId}
          aria-activedescendant={showList && results[active] ? optionId(active) : undefined}
          placeholder={text.placeholder}
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setActive(0);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={onKeyDown}
          className="h-10 w-full rounded-md border border-input bg-card pr-3 pl-9 text-base outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        />
      </div>
      <ul
        id={listId}
        role="listbox"
        aria-label={text.label}
        hidden={!showList || results.length === 0}
        className="absolute z-30 mt-1 max-h-80 w-full overflow-auto rounded-md border bg-popover py-1 shadow-md"
      >
        {results.map((entry, i) => (
          <li
            key={`${entry.kind}:${entry.id}`}
            id={optionId(i)}
            role="option"
            aria-selected={i === active}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => pick(entry)}
            onMouseEnter={() => setActive(i)}
            className="flex min-h-10 cursor-pointer flex-col justify-center px-3 py-1 aria-selected:bg-accent"
          >
            <span className="text-sm">{entry.label}</span>
            <span className="text-xs text-muted-foreground">
              {text.kinds[entry.kind]} · <span className="font-mono">{entry.id}</span>
            </span>
          </li>
        ))}
      </ul>
      <p role="status" className={showList && results.length === 0 ? "mt-1 text-sm text-muted-foreground" : "sr-only"}>
        {status}
      </p>
    </div>
  );
}
