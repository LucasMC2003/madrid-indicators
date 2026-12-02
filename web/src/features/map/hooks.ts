"use client";
import { useSyncExternalStore } from "react";

function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const list = window.matchMedia(query);
      list.addEventListener("change", onChange);
      return () => list.removeEventListener("change", onChange);
    },
    () => window.matchMedia(query).matches,
    () => false,
  );
}

/** ≥ lg (1024 px): side panel docked; below, bottom sheet. */
export const useIsDesktop = () => useMediaQuery("(min-width: 1024px)");
export const useReducedMotion = () => useMediaQuery("(prefers-reduced-motion: reduce)");

let mountedSearch: string | null = null;
const subscribeOnce = () => () => {
  mountedSearch = null;
};

/**
 * The page's query string as it was when the map mounted (null while pre-rendering). Later URL writes by the
 * page do not change it, so it can seed state without effects.
 */
export function useInitialSearch(): string | null {
  return useSyncExternalStore(subscribeOnce, () => (mountedSearch ??= window.location.search), () => null);
}
