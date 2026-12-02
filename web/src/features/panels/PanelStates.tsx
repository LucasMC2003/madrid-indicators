"use client";
/** Loading / error / empty states of the side panels (DESIGN.md §6 content states). */
import type { ReactNode } from "react";
import commonCopy from "@/copy/es/common.json";
import factsheetCopy from "@/copy/es/factsheet.json";
import type { AsyncState } from "@/lib/data/client";

const copy = { common: commonCopy, factsheet: factsheetCopy };

const states = copy.common.states;

export function PanelLoading() {
  return (
    <div aria-busy="true" className="space-y-3 py-2">
      <p className="text-sm text-muted-foreground">{states.loading}</p>
      <div className="h-7 w-2/3 rounded-sm bg-muted" />
      <div className="h-24 w-full rounded-sm bg-muted" />
    </div>
  );
}

export function PanelError({ retry }: { retry: () => void }) {
  return (
    <div role="alert" className="space-y-2 rounded-md border border-destructive p-3 text-sm text-destructive">
      <p>{states.error}</p>
      <button
        type="button"
        onClick={retry}
        className="inline-flex min-h-10 items-center rounded-md border border-input bg-card px-3 font-medium text-foreground hover:bg-muted"
      >
        {states.retry}
      </button>
    </div>
  );
}

export function PanelEmpty() {
  return <p className="py-2 text-sm text-muted-foreground">{copy.factsheet.panel.empty}</p>;
}

/** Renders the state of ``data``; ``children`` receives the loaded value. */
export function PanelData<T>({
  state,
  children,
}: {
  state: AsyncState<T> & { retry: () => void };
  children: (data: T) => ReactNode;
}) {
  if (state.status === "loading") return <PanelLoading />;
  if (state.status === "error") return <PanelError retry={state.retry} />;
  return <>{children(state.data)}</>;
}

export function Facts({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-2 text-sm">
      {items.map(([label, value]) => (
        <div key={label} className="contents">
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="text-right tabular">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export const panelLink = "text-primary underline underline-offset-2 hover:text-primary-hover";
