"use client";
/**
 * Side-panel slot: announces the selection (aria-live) and renders the panel registered for its kind.
 * FROZEN contract (stage 3 T3). Layout (docking, bottom sheet) belongs to the map page (T4).
 */
import { useEffect, useId, useRef, useState } from "react";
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
  const emptyRef = useRef<HTMLParagraphElement>(null);
  // Set by "Cerrar": focus must not fall to <body> when the button unmounts (WCAG 2.4.3).
  const [closedByButton, setClosedByButton] = useState(false);
  const text = copy.common.selection;

  const label = selection ? (labels.get(`${selection.kind}:${selection.id}`) ?? selection.id) : null;
  const announcement = label ? fill(text.announce, { label }) : closedByButton ? text.cleared : "";

  useEffect(() => {
    if (closedByButton && !selection) emptyRef.current?.focus();
  }, [closedByButton, selection]);

  const close = () => {
    setClosedByButton(true);
    clear();
  };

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
            <Button variant="ghost" size="sm" onClick={close}>
              {text.close}
            </Button>
          </div>
          <PanelBoundary key={`${selection.kind}:${selection.id}`}>
            <Panel id={selection.id} />
          </PanelBoundary>
        </div>
      ) : (
        <p
          ref={emptyRef}
          tabIndex={-1}
          className="rounded-sm text-sm text-muted-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          {text.empty}
        </p>
      )}
    </section>
  );
}
