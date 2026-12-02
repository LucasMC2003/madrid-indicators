"use client";
/** Client islands of the fact sheet: print button and the page URL printed in the footer. */
import { useSyncExternalStore } from "react";
import { Printer } from "lucide-react";

const subscribe = () => () => {};

export function PrintButton({ label }: { label: string }) {
  return (
    <button
      type="button"
      onClick={() => window.print()}
      className="inline-flex min-h-10 items-center gap-2 rounded-md border border-input bg-card px-3 text-sm font-medium hover:bg-muted"
    >
      <Printer aria-hidden="true" className="size-4" strokeWidth={1.75} />
      {label}
    </button>
  );
}

/** Absolute URL of the page once hydrated; the path on the server-rendered HTML. */
export function PageUrl({ path }: { path: string }) {
  const href = useSyncExternalStore(
    subscribe,
    () => `${window.location.origin}${path}`,
    () => path,
  );
  return <span className="font-mono">{href}</span>;
}
