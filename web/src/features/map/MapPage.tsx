"use client";
/**
 * Map page (`/`, T4): search, layer switcher, method note, lazy MapLibre map with legend and zoom buttons, and the
 * frozen selection slot docked right on ≥ lg or as a bottom sheet below the map on smaller screens.
 */
import { InfoIcon } from "lucide-react";
import Link from "next/link";
import { useCallback, useMemo, useState, type ReactNode } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import commonCopy from "@/copy/es/common.json";
import mapCopy from "@/copy/es/map.json";
import { fetchManifest, fetchSearchIndex, useData } from "@/lib/data/client";
import { parseMapUrlState, type Layer, type MapView as View, type Selection } from "@/lib/url-state";
import { SelectionPanel } from "@/features/selection/SelectionPanel";
import { SelectionUrlSync } from "@/features/selection/SelectionUrlSync";
import { useSelection } from "@/features/selection/store";
import type { SearchEntry } from "@/types/generated/search-index";
import { useInitialSearch, useIsDesktop, useReducedMotion } from "./hooks";
import { LayerSwitcher } from "./LayerSwitcher";
import { Legend } from "./Legend";
import { MapErrorAlert, MapView, type FitRequest } from "./MapView";
import { SearchBox } from "./SearchBox";
import type { IndicatorBreaks } from "./style";
import { queryWith } from "./view";

const copy = { common: commonCopy, map: mapCopy };

const text = copy.map;
const LINK = "text-primary underline underline-offset-2 hover:text-primary-hover";

function writeQuery(patch: Parameters<typeof queryWith>[1]) {
  const next = queryWith(window.location.search, patch);
  window.history.replaceState(window.history.state, "", `${window.location.pathname}${next ? `?${next}` : ""}`);
}

function MethodNote() {
  return (
    <p className="flex items-start gap-2 rounded-md bg-warning px-3 py-2 text-sm text-warning-foreground" data-testid="method-note">
      <InfoIcon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <span>
        {text.methodNote}{" "}
        <Link href="/metodologia/" className="underline underline-offset-2">
          {text.methodLink}
        </Link>
      </span>
    </p>
  );
}

function SidePanel() {
  return (
    <div className="space-y-4 p-4">
      <SelectionPanel />
      <Link href="/datos/" className={`inline-flex min-h-6 items-center ${LINK}`}>
        {text.seeTable}
      </Link>
    </div>
  );
}

interface SheetProps {
  legend: ReactNode;
  hasSelection: boolean;
  selectionKey: string;
}

/** Mobile bottom sheet in the page flow (never covers focused content): tabs Leyenda / Selección. */
function BottomSheet({ legend, hasSelection, selectionKey }: SheetProps) {
  const [expanded, setExpanded] = useState(false);
  const [chosen, setChosen] = useState<{ tab: string; forKey: string } | null>(null);
  const tab = chosen?.forKey === selectionKey ? chosen.tab : hasSelection ? "seleccion" : "leyenda";
  return (
    <section aria-label={text.legend.title} className="border-t bg-card" data-testid="bottom-sheet">
      <button
        type="button"
        aria-expanded={expanded}
        aria-controls="map-sheet-content"
        onClick={() => setExpanded((e) => !e)}
        className="flex h-11 w-full items-center justify-center gap-2 text-sm focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
      >
        <span aria-hidden="true" className="h-1 w-10 rounded-full bg-[var(--input)]" />
        <span className="sr-only">{expanded ? text.sheet.collapse : text.sheet.expand}</span>
      </button>
      <div
        id="map-sheet-content"
        tabIndex={expanded ? undefined : 0}
        className={expanded ? "px-4 pb-4" : "max-h-[40svh] overflow-auto px-4 pb-4 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"}
      >
        <Tabs value={tab} onValueChange={(value) => setChosen({ tab: value, forKey: selectionKey })}>
          <TabsList>
            <TabsTrigger value="leyenda" className="min-h-6 text-foreground data-active:font-semibold">
              {text.sheet.legendTab}
            </TabsTrigger>
            <TabsTrigger value="seleccion" className="min-h-6 text-foreground data-active:font-semibold">
              {text.sheet.selectionTab}
            </TabsTrigger>
          </TabsList>
          <TabsContent value="leyenda">{legend}</TabsContent>
          <TabsContent value="seleccion" forceMount hidden={tab !== "seleccion"}>
            <SidePanel />
          </TabsContent>
        </Tabs>
      </div>
    </section>
  );
}

export function MapPage() {
  const manifest = useData(fetchManifest, "manifest");
  const searchIndex = useData(fetchSearchIndex, "search");
  const initialSearch = useInitialSearch();
  const initial = useMemo(() => (initialSearch === null ? null : parseMapUrlState(initialSearch)), [initialSearch]);
  const isDesktop = useIsDesktop();
  const reducedMotion = useReducedMotion();
  const selection = useSelection((s) => s.selection);
  const source = useSelection((s) => s.source);
  const select = useSelection((s) => s.select);

  const [layers, setLayers] = useState<{ capa: Layer; zbs: boolean } | null>(null);
  const capa = layers?.capa ?? initial?.capa ?? "e2sfca";
  const zbs = layers?.zbs ?? initial?.zbs ?? false;
  const [searchFit, setSearchFit] = useState<FitRequest | null>(null);

  const breaks: IndicatorBreaks = useMemo(() => {
    const all = manifest.status === "ready" ? manifest.data.class_breaks : {};
    return { e2sfca: all.e2sfca, two_sfca: all.two_sfca };
  }, [manifest]);

  // A selection restored from the URL without a view is framed once the search index gives its extent.
  const urlFit = useMemo<FitRequest | null>(() => {
    if (source !== "url" || !selection || initial?.view || searchIndex.status !== "ready") return null;
    const entry = searchIndex.data.entries.find((e) => e.kind === selection.kind && e.id === selection.id);
    return entry ? { bbox: entry.bbox, nonce: 0 } : null;
  }, [source, selection, initial, searchIndex]);

  const onLayer = (next: Layer) => {
    setLayers({ capa: next, zbs });
    writeQuery({ capa: next });
  };
  const onZbs = (next: boolean) => {
    setLayers({ capa, zbs: next });
    writeQuery({ zbs: next });
  };
  const onPick = (entry: SearchEntry) => {
    select({ kind: entry.kind, id: entry.id }, "search");
    setSearchFit((previous) => ({ bbox: entry.bbox, nonce: (previous?.nonce ?? 0) + 1 }));
  };
  const onSelect = useCallback((picked: Selection) => select(picked, "map"), [select]);
  const onMoveEnd = useCallback((view: View) => writeQuery({ view }), []);

  const legend = <Legend capa={capa} breaks={breaks} />;
  const ready = manifest.status === "ready" && initial !== null;

  return (
    <div className="flex flex-1 flex-col lg:h-[calc(100dvh-var(--header-height))] lg:min-h-[600px] lg:flex-row">
      <SelectionUrlSync />
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="space-y-3 border-b bg-card px-4 py-3">
          <h1 className="text-xl font-semibold text-balance">{text.title}</h1>
          <div className="grid gap-3 md:grid-cols-[minmax(0,22rem)_1fr] md:items-start">
            <SearchBox onPick={onPick} />
            <LayerSwitcher capa={capa} zbs={zbs} onLayer={onLayer} onZbs={onZbs} />
          </div>
          <MethodNote />
        </div>
        {ready ? (
          <MapView
            breaks={breaks}
            capa={capa}
            zbs={zbs}
            initialView={initial.view}
            selection={selection}
            fitRequest={source === "search" ? searchFit : urlFit}
            reducedMotion={reducedMotion}
            onSelect={onSelect}
            onMoveEnd={onMoveEnd}
            className="min-h-[60svh] flex-1 lg:min-h-0"
            overlay={
              isDesktop ? (
                <section
                  aria-label={text.legend.title}
                  tabIndex={0}
                  className="absolute bottom-8 left-3 z-10 max-h-[calc(100%-4rem)] w-60 overflow-auto rounded-md bg-card p-3 shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                >
                  {legend}
                </section>
              ) : null
            }
          />
        ) : (
          <div className="min-h-[60svh] flex-1 bg-[var(--muted)] p-3" data-testid="map" data-state={manifest.status === "error" ? "error" : "loading"} aria-busy="true">
            {manifest.status === "error" ? (
              <MapErrorAlert message={text.error.tiles} onRetry={manifest.retry} />
            ) : (
              <p className="inline-block rounded-md bg-card px-3 py-1.5 text-sm shadow-sm">{text.loading}</p>
            )}
          </div>
        )}
      </div>
      {isDesktop ? (
        <aside className="w-[400px] shrink-0 overflow-auto border-l bg-card" aria-label={copy.common.selection.regionLabel}>
          <SidePanel />
        </aside>
      ) : (
        <BottomSheet legend={legend} hasSelection={selection !== null} selectionKey={selection ? `${selection.kind}:${selection.id}` : ""} />
      )}
    </div>
  );
}
