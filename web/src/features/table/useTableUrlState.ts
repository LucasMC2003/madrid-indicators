"use client";
/** Table URL state (`nivel`, `orden`, `dir`) read and written only through @/lib/url-state. */
import { useCallback, useMemo, useSyncExternalStore } from "react";
import { parseTableUrlState, serializeTableUrlState, type TableUrlState } from "@/lib/url-state";

const EVENT = "table-url-state";

function subscribe(onChange: () => void) {
  window.addEventListener("popstate", onChange);
  window.addEventListener(EVENT, onChange);
  return () => {
    window.removeEventListener("popstate", onChange);
    window.removeEventListener(EVENT, onChange);
  };
}

export function useTableUrlState(): [TableUrlState, (next: TableUrlState) => void] {
  const search = useSyncExternalStore(
    subscribe,
    () => window.location.search,
    () => "",
  );
  const state = useMemo(() => parseTableUrlState(search), [search]);
  const setState = useCallback((next: TableUrlState) => {
    const query = serializeTableUrlState(next);
    window.history.replaceState(window.history.state, "", `${window.location.pathname}${query ? `?${query}` : ""}`);
    window.dispatchEvent(new Event(EVENT));
  }, []);
  return [state, setState];
}
