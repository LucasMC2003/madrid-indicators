"use client";
/**
 * Map canvas with zoom buttons, hover tooltip and loading/error states. MapLibre is loaded on mount through
 * `import("./engine")`, so it never enters the initial JS of the route.
 */
import { HomeIcon, MinusIcon, PlusIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import mapCopy from "@/copy/es/map.json";
import { BASEMAP_URL, dataUrl, GLYPHS_URL } from "@/lib/config";
import type { Layer, MapView as View, Selection } from "@/lib/url-state";
import type { MapController, MapFailure } from "./engine";
import type { IndicatorBreaks } from "./style";
import { cameraDuration, pickSelection, tooltipFor, type PickedFeature, type Tooltip } from "./view";

const copy = { map: mapCopy };

const text = copy.map;

export interface FitRequest {
  bbox: [number, number, number, number];
  nonce: number;
}

interface Props {
  breaks: IndicatorBreaks;
  capa: Layer;
  zbs: boolean;
  initialView: View | null;
  selection: Selection | null;
  fitRequest: FitRequest | null;
  reducedMotion: boolean;
  onSelect: (selection: Selection) => void;
  onMoveEnd: (view: View) => void;
  overlay?: ReactNode;
  className?: string;
}

type Status = { state: "loading" } | { state: "ready" } | { state: "error"; failure: MapFailure };

const ICON_BUTTON =
  "size-10 rounded-md border border-input bg-card text-foreground shadow-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring focus-visible:shadow-[0_0_0_4px_white]";

export function MapView(props: Props) {
  const { breaks, capa, zbs, initialView, selection, fitRequest, reducedMotion, onSelect, onMoveEnd, overlay, className } = props;
  const container = useRef<HTMLDivElement>(null);
  const controller = useRef<MapController | null>(null);
  const [status, setStatus] = useState<Status>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [tip, setTip] = useState<{ tooltip: Tooltip; x: number; y: number } | null>(null);
  const tipShown = tip !== null;

  // Hover content must be dismissible without moving the pointer (WCAG 1.4.13).
  useEffect(() => {
    if (!tipShown) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setTip(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [tipShown]);

  // Latest values for callbacks registered once per map instance.
  const latest = useRef({ capa, zbs, breaks, selection, onSelect, onMoveEnd, initialView, reducedMotion, fitRequest });
  useEffect(() => {
    latest.current = { capa, zbs, breaks, selection, onSelect, onMoveEnd, initialView, reducedMotion, fitRequest };
  });

  useEffect(() => {
    let cancelled = false;
    const element = container.current;
    if (!element) return;
    import("./engine")
      .then(async ({ createMap }) => {
        if (cancelled) return;
        const now = latest.current;
        const created = await createMap(
          {
            container: element,
            tilesUrl: dataUrl("tiles/indicators.pmtiles"),
            basemapUrl: BASEMAP_URL,
            glyphsUrl: GLYPHS_URL,
            breaks: now.breaks,
            capa: now.capa,
            zbs: now.zbs,
            view: now.initialView,
            reducedMotion: now.reducedMotion,
          },
          {
            onReady: () => !cancelled && setStatus({ state: "ready" }),
            onError: (failure) => !cancelled && setStatus({ state: "error", failure }),
            onClick: (features: PickedFeature[], zoom: number) => {
              const picked = pickSelection(features, zoom);
              if (picked) latest.current.onSelect(picked);
            },
            onHover: (feature, point) => {
              if (!feature || !point) return setTip(null);
              setTip({ tooltip: tooltipFor(feature, latest.current.capa, latest.current.breaks), x: point.x, y: point.y });
            },
            onMoveEnd: (view) => latest.current.onMoveEnd(view),
          },
        );
        if (cancelled) return created.destroy();
        controller.current = created;
        // State may have changed while MapLibre was loading.
        created.setLayers(latest.current.capa, latest.current.zbs);
        created.setSelection(latest.current.selection);
        const pendingFit = latest.current.fitRequest;
        if (pendingFit) created.fitBbox(pendingFit.bbox, 0);
      })
      .catch(() => !cancelled && setStatus({ state: "error", failure: "webgl" }));
    return () => {
      cancelled = true;
      controller.current?.destroy();
      controller.current = null;
    };
  }, [attempt]);

  useEffect(() => controller.current?.setLayers(capa, zbs), [capa, zbs]);
  useEffect(() => controller.current?.setSelection(selection), [selection]);
  useEffect(() => {
    if (fitRequest) controller.current?.fitBbox(fitRequest.bbox, cameraDuration(reducedMotion));
  }, [fitRequest, reducedMotion]);

  const duration = cameraDuration(reducedMotion);
  const retry = () => {
    setStatus({ state: "loading" });
    setAttempt((a) => a + 1);
  };

  return (
    <div className={`relative isolate overflow-hidden bg-[var(--muted)] ${className ?? ""}`}>
      <div
        key={attempt}
        ref={container}
        data-testid="map"
        data-state={status.state}
        aria-busy={status.state === "loading"}
        // Inline: MapLibre's unlayered `.maplibregl-map { position: relative }` would beat a Tailwind utility.
        style={{ position: "absolute", inset: 0 }}
        onMouseLeave={() => setTip(null)}
      />
      {status.state === "loading" ? (
        <p className="absolute top-3 left-3 z-10 rounded-md bg-card px-3 py-1.5 text-sm shadow-sm">{text.loading}</p>
      ) : null}
      {status.state === "error" ? (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-card/95 p-4">
          <MapErrorAlert message={status.failure === "webgl" ? text.error.webgl : text.error.tiles} onRetry={retry} />
        </div>
      ) : null}
      <div role="group" aria-label={text.zoom.group} className="absolute top-3 right-3 z-10 flex flex-col gap-2">
        <button type="button" className={ICON_BUTTON} aria-label={text.zoom.in} onClick={() => controller.current?.zoomBy(1, duration)}>
          <PlusIcon aria-hidden="true" className="mx-auto size-5" />
        </button>
        <button type="button" className={ICON_BUTTON} aria-label={text.zoom.out} onClick={() => controller.current?.zoomBy(-1, duration)}>
          <MinusIcon aria-hidden="true" className="mx-auto size-5" />
        </button>
        <button type="button" className={ICON_BUTTON} aria-label={text.zoom.reset} onClick={() => controller.current?.resetView(duration)}>
          <HomeIcon aria-hidden="true" className="mx-auto size-5" />
        </button>
      </div>
      {tip ? (
        <div
          data-testid="map-tooltip"
          className="pointer-events-none absolute z-10 max-w-64 rounded-md bg-popover px-3 py-2 text-sm shadow-md"
          style={{ left: tip.x + 12, top: tip.y + 12 }}
        >
          <p className="font-semibold">{tip.tooltip.title}</p>
          <p className="tabular-nums">
            {tip.tooltip.value}
            {tip.tooltip.detail ? <span className="text-muted-foreground"> · {tip.tooltip.detail}</span> : null}
          </p>
        </div>
      ) : null}
      {overlay}
    </div>
  );
}

/** Map failure (tiles, WebGL or the manifest): what happened, retry, and the same data without the map. */
export function MapErrorAlert({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <Alert variant="destructive" className="max-w-md" data-testid="map-error">
      <AlertTitle>{text.error.title}</AlertTitle>
      <AlertDescription>
        <p>{message}</p>
        <p className="text-foreground">{text.error.help}</p>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <Button type="button" onClick={onRetry} className="h-10 px-4">
            {text.error.retry}
          </Button>
          <Link href="/datos/" className="text-primary underline underline-offset-2">
            {text.seeTable}
          </Link>
          <Link href="/datos/?nivel=municipios" className="text-primary underline underline-offset-2">
            {text.error.factsheets}
          </Link>
        </div>
      </AlertDescription>
    </Alert>
  );
}
