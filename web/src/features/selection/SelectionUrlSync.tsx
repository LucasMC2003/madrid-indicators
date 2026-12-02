"use client";
/** Keeps the selection store and the `sel` URL parameter in sync. FROZEN contract (stage 3 T3). */
import { useEffect } from "react";
import { parseMapUrlState, serializeMapUrlState } from "@/lib/url-state";
import { useSelection } from "./store";

export function SelectionUrlSync() {
  const selection = useSelection((s) => s.selection);

  useEffect(() => {
    const initial = parseMapUrlState(window.location.search).sel;
    if (initial) useSelection.getState().select(initial, "url");
  }, []);

  useEffect(() => {
    const state = parseMapUrlState(window.location.search);
    const next = serializeMapUrlState({ ...state, sel: selection });
    const current = window.location.search.replace(/^\?/, "");
    if (next !== current) {
      window.history.replaceState(null, "", `${window.location.pathname}${next ? `?${next}` : ""}`);
    }
  }, [selection]);

  return null;
}
