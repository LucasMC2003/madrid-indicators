/** Municipality fact sheet, pre-rendered per municipio (wireframe docs/design/fact-sheet.md, print DESIGN.md §9). */
import Link from "next/link";
import { Download, Info, MapPin } from "lucide-react";
import commonCopy from "@/copy/es/common.json";
import factsheetCopy from "@/copy/es/factsheet.json";
import { fill } from "@/copy/fill";
import { dataUrl } from "@/lib/config";
import { formatDistance, formatInteger } from "@/lib/format";
import { TOKENS } from "@/lib/tokens";
import type { FactSheet } from "@/types/generated/fact-sheet";
import type { Manifest } from "@/types/generated/manifest";
import { BarChart } from "./BarChart";
import { comparisonRows, isWithoutAccess, modelRows } from "./chart-data";
import { Kpis } from "./Kpis";
import { PageUrl, PrintButton } from "./PrintControls";
import { HospitalsBlock, SectionsBlock, ZbsBlock } from "./SheetTables";
import { Sources } from "./Sources";

const copy = { common: commonCopy, factsheet: factsheetCopy };

const text = copy.factsheet;
const DEFAULT_CATCHMENT_M = 3600;

const PRINT_CSS = `
@media print {
  @page { size: A4; margin: 15mm 14mm 18mm; }
  html { font-size: 10.5pt; }
  footer[data-testid="site-footer"] { display: none; }
  [data-factsheet] h1 { font-size: 18pt; }
  [data-factsheet] h2 { font-size: 13pt; }
  [data-factsheet] table { font-size: 9pt; }
  [data-factsheet] thead { display: table-header-group; }
  [data-factsheet] tr, [data-factsheet] figure, [data-factsheet] dl > div { break-inside: avoid; }
  [data-factsheet] section > h2 { break-after: avoid; }
  [data-factsheet] .bg-card, [data-factsheet] .bg-accent { background: #fff; }
}`;

function catchment(manifest: Manifest): number {
  const value = Number(manifest.parameters.d0_m);
  return Number.isFinite(value) && value > 0 ? value : DEFAULT_CATCHMENT_M;
}

const actionClass =
  "inline-flex min-h-10 items-center gap-2 rounded-md border border-input bg-card px-3 text-sm font-medium hover:bg-muted";

function Header({ sheet }: { sheet: FactSheet }) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div className="space-y-1">
        <p className="hidden text-sm print:block">{text.print.title}</p>
        <h1 className="text-3xl font-semibold">{sheet.name}</h1>
        <p className="text-muted-foreground">
          {fill(text.subtitle, {
            cmun: sheet.cmun,
            sections: formatInteger(sheet.n_sections),
            hospitals: formatInteger(sheet.n_hospitals),
          })}
        </p>
      </div>
      <div data-no-print role="group" aria-label={text.actions.label} className="flex w-full flex-wrap gap-2 sm:w-auto">
        <Link href={`/?sel=municipio:${sheet.cmun}`} className={actionClass}>
          <MapPin aria-hidden="true" className="size-4" strokeWidth={1.75} />
          {text.actions.map}
        </Link>
        <a href={dataUrl("tables/sections.csv")} download className={actionClass}>
          <Download aria-hidden="true" className="size-4" strokeWidth={1.75} />
          {text.actions.csv}
        </a>
        <PrintButton label={text.actions.print} />
      </div>
    </header>
  );
}

function Notes({ sheet, manifest, catchmentM }: { sheet: FactSheet; manifest: Manifest; catchmentM: number }) {
  const nearest = sheet.nearest_hospitals[0];
  return (
    <>
      <div
        data-testid="method-note"
        className="flex gap-3 rounded-md border border-input bg-warning p-3 text-sm text-warning-foreground"
      >
        <Info aria-hidden="true" className="mt-0.5 size-5 shrink-0" strokeWidth={1.75} />
        <div className="space-y-1">
          <p>{manifest.method_note}</p>
          {sheet.community_border ? <p>{text.notes.border}</p> : null}
        </div>
      </div>
      {isWithoutAccess(sheet.nearest_hospitals, catchmentM) ? (
        <div data-testid="zero-access" className="rounded-md border border-input bg-card p-3">
          <p className="font-semibold">{text.notes.zeroAccess}</p>
          {nearest ? (
            <p className="text-sm">
              {fill(text.notes.nearest, {
                name: nearest.name,
                municipality: nearest.municipality,
                distance: formatDistance(nearest.distance_m),
              })}
            </p>
          ) : null}
        </div>
      ) : null}
    </>
  );
}

function Neighbours({ sheet }: { sheet: FactSheet }) {
  const t = text.neighbours;
  return (
    <section aria-labelledby="neighbours-heading" className="space-y-4">
      <h2 id="neighbours-heading" className="text-2xl font-semibold">
        {t.heading}
      </h2>
      {sheet.neighbours.length ? (
        <BarChart
          id="neighbours"
          title={t.chart}
          description={copy.common.glossary.e2sfcaUnit}
          rowHeader={t.col}
          series={[{ key: "e2sfca", label: "E2SFCA", color: TOKENS["seq-4"] }]}
          rows={[
            { key: sheet.cmun, label: sheet.name, values: [sheet.e2sfca], highlight: true },
            ...[...sheet.neighbours]
              .sort((a, b) => (b.e2sfca ?? -1) - (a.e2sfca ?? -1))
              .map((n) => ({ key: n.cmun, label: n.name, values: [n.e2sfca] })),
          ]}
        />
      ) : (
        <p>{t.empty}</p>
      )}
    </section>
  );
}

function Charts({ sheet, manifest }: { sheet: FactSheet; manifest: Manifest }) {
  const base = String(manifest.parameters.demand_model ?? "dasymetric_landuse");
  const models = modelRows(sheet.models, base);
  return (
    <>
      <section aria-labelledby="comparison-section" className="space-y-4">
        <h2 id="comparison-section" className="text-2xl font-semibold">
          {text.comparison.heading}
        </h2>
        <BarChart
          id="comparison"
          title={text.comparison.chart}
          description={text.comparison.description}
          rowHeader={text.comparison.col}
          series={[
            { key: "e2sfca", label: "E2SFCA", color: TOKENS["seq-5"] },
            { key: "two_sfca", label: "2SFCA", color: TOKENS["seq-3"] },
          ]}
          rows={comparisonRows(sheet)}
        />
      </section>
      <section aria-labelledby="models-section" className="space-y-4">
        <h2 id="models-section" className="text-2xl font-semibold">
          {text.models.heading}
        </h2>
        <BarChart
          id="models"
          title={text.models.chart}
          description={text.models.description}
          rowHeader={text.models.col}
          series={[{ key: "e2sfca", label: "E2SFCA", color: TOKENS["petrol-700"] }]}
          rows={models.map((m) => ({
            key: m.key,
            label: m.isBase ? `${m.label} ${text.models.base}` : m.label,
            values: [m.value],
            highlight: m.isBase,
          }))}
        />
      </section>
    </>
  );
}

export function FactSheetView({ sheet, manifest }: { sheet: FactSheet; manifest: Manifest }) {
  const catchmentM = catchment(manifest);
  const path = `/municipio/${sheet.cmun}/`;
  return (
    <article data-factsheet className="mx-auto w-full max-w-5xl space-y-8 px-4 py-6 print:max-w-none print:px-0">
      <style>{PRINT_CSS}</style>
      <Header sheet={sheet} />
      <Notes sheet={sheet} manifest={manifest} catchmentM={catchmentM} />
      <Kpis sheet={sheet} manifest={manifest} />
      <Neighbours sheet={sheet} />
      <Charts sheet={sheet} manifest={manifest} />
      <SectionsBlock sheet={sheet} breaks={manifest.class_breaks.e2sfca} />
      <HospitalsBlock sheet={sheet} catchmentM={catchmentM} />
      <ZbsBlock sheet={sheet} />
      <Sources manifest={manifest} />
      <div
        data-testid="print-footer"
        className="hidden border-t pt-2 text-xs print:block"
      >
        <p>
          {text.sources.version} <span className="font-mono">{manifest.version}</span> · <PageUrl path={path} /> ·{" "}
          {text.print.short}
        </p>
        <p>{manifest.attributions.map((a) => a.text).join(" · ")}</p>
      </div>
    </article>
  );
}
