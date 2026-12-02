/**
 * Selection store shared by the map, search, side panel and URL. FROZEN contract (stage 3 T3).
 * Writers: map clicks and search (T4), panels' close button (T5). The URL is synced by <SelectionUrlSync />.
 */
import { create } from "zustand";
import type { Selection } from "@/lib/url-state";

export type SelectionSource = "map" | "search" | "url" | "panel" | "table";

interface SelectionState {
  selection: Selection | null;
  source: SelectionSource | null;
  select: (selection: Selection, source: SelectionSource) => void;
  clear: () => void;
}

export const useSelection = create<SelectionState>((set) => ({
  selection: null,
  source: null,
  select: (selection, source) => set({ selection, source }),
  clear: () => set({ selection: null, source: "panel" }),
}));
