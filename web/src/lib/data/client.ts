"use client";
/** Client-side data access (fetch from the pinned version folder). FROZEN contract (stage 3 T3). */
import { useEffect, useMemo, useState } from "react";
import type { FactSheet } from "@/types/generated/fact-sheet";
import type { Manifest } from "@/types/generated/manifest";
import type { SearchIndex } from "@/types/generated/search-index";
import { dataUrl } from "../config";
import { parseCsv } from "../csv";

const cache = new Map<string, Promise<unknown>>();

async function load<T>(relative: string, parse: (response: Response) => Promise<T>): Promise<T> {
  if (!cache.has(relative)) {
    const promise = fetch(dataUrl(relative)).then((response) => {
      if (!response.ok) throw new Error(`${relative}: HTTP ${response.status}`);
      return parse(response);
    });
    promise.catch(() => cache.delete(relative));
    cache.set(relative, promise);
  }
  return cache.get(relative) as Promise<T>;
}

export const fetchManifest = () => load<Manifest>("manifest.json", (r) => r.json());
export const fetchSearchIndex = () => load<SearchIndex>("index/search.json", (r) => r.json());
export const fetchFactSheet = (cmun: string) =>
  load<FactSheet>(`sheets/municipalities/${cmun}.json`, (r) => r.json());
export const TABLES = ["sections", "zbs", "municipalities", "grid_250m", "facilities"] as const;
export type TableName = (typeof TABLES)[number];
export const fetchTable = (name: TableName) => load(`tables/${name}.csv`, async (r) => parseCsv(await r.text()));
export const tableUrl = (name: TableName) => dataUrl(`tables/${name}.csv`);

export type AsyncState<T> = { status: "loading" } | { status: "error"; error: Error } | { status: "ready"; data: T };

/** React hook around one of the fetchers above; `retry()` refetches after an error. */
export function useData<T>(fetcher: () => Promise<T>, key: string): AsyncState<T> & { retry: () => void } {
  const [attempt, setAttempt] = useState(0);
  const token = `${key}#${attempt}`;
  const [result, setResult] = useState<{ token: string; state: AsyncState<T> } | null>(null);
  useEffect(() => {
    let live = true;
    fetcher().then(
      (data) => live && setResult({ token, state: { status: "ready", data } }),
      (error: Error) => live && setResult({ token, state: { status: "error", error } }),
    );
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `token` identifies the fetcher and attempt
  }, [token]);
  const state: AsyncState<T> = result?.token === token ? result.state : { status: "loading" };
  return { ...state, retry: () => setAttempt((a) => a + 1) };
}

/** `kind:id` → label map from the search index (empty until loaded). */
export function useSearchLabels(): Map<string, string> {
  const state = useData(fetchSearchIndex, "search");
  const entries = state.status === "ready" ? state.data.entries : null;
  return useMemo(() => new Map((entries ?? []).map((e) => [`${e.kind}:${e.id}`, e.label])), [entries]);
}
