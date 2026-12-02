"use client";
/**
 * Side-panel slot: announces the selection (aria-live) and renders the panel registered for its kind.
 * FROZEN contract (stage 3 T3). Layout (docking, bottom sheet) belongs to the map page (T4).
 */
import { useId } from "react";
import { Button } from "@/components/ui/button";
import commonCopy from "@/copy/es/common.json";
import { fill } from "@/copy/fill";
import { panels } from "@/features/panels/registry";
import { useSearchLabels } from "@/lib/data/client";
import { PanelBoundary } from "./PanelBoundary";
import { useSelection } from "./store";

const copy = { common: commonCopy };

export function SelectionPanel({ className }: { className?: string }) {
  const { selection, clear } = useSelection();
  const labels = useSearchLabels();
  const headingId = useId();
  const text = copy.common.selection;

  const label = selection ? (labels.get(`${selection.kind}:${selection.id}`) ?? selection.id) : null;
  const announcement = label ? fill(text.announce, { label }) : "";

  const Panel = selection ? panels[selection.kind] : null;
  return (
    <section aria-labelledby={headingId} className={className} data-testid="selection-panel">
      <div aria-live="polite" role="status" className="sr-only">
        {announcement}
      </div>
      <h2 id={headingId} className="sr-only">
        {text.regionLabel}
      </h2>
      {selection && Panel ? (
        <div>
          <div className="flex items-start justify-between gap-2">
            <p className="text-sm text-muted-foreground">
              {text.kinds[selection.kind]}
              <span className="sr-only">: {label}</span>
            </p>
            <Button variant="ghost" size="sm" onClick={clear}>
              {text.close}
            </Button>
          </div>
          <PanelBoundary key={`${selection.kind}:${selection.id}`}>
            <Panel id={selection.id} />
          </PanelBoundary>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{text.empty}</p>
      )}
    </section>
  );
}
