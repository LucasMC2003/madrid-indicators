/** KPI blocks of the fact sheet (E2SFCA, 2SFCA, population, supply from other municipalities). */
import type { ReactNode } from "react";
import factsheetCopy from "@/copy/es/factsheet.json";
import { fill } from "@/copy/fill";
import { formatIndicator, formatInteger, formatPercent, formatRank } from "@/lib/format";
import type { FactSheet } from "@/types/generated/fact-sheet";
import type { Manifest } from "@/types/generated/manifest";
import { ClassChip } from "./ClassChip";

const copy = { factsheet: factsheetCopy };

const text = copy.factsheet.kpi;

function Kpi({ label, value, children }: { label: string; value: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col gap-1 rounded-md border bg-card p-4 break-inside-avoid">
      <dt className="text-sm font-semibold">{label}</dt>
      <dd className="text-4xl leading-10 font-bold tabular">{value}</dd>
      {children ? <dd className="flex flex-col gap-1 text-sm text-muted-foreground">{children}</dd> : null}
    </div>
  );
}

export function Kpis({ sheet, manifest }: { sheet: FactSheet; manifest: Manifest }) {
  const breaks = manifest.class_breaks;
  return (
    <section aria-labelledby="kpi-heading">
      <h2 id="kpi-heading" className="sr-only">
        {text.heading}
      </h2>
      <dl data-testid="kpis" className="grid grid-cols-1 gap-3 min-[375px]:grid-cols-2 lg:grid-cols-4 print:grid-cols-4">
        <Kpi label={text.e2sfca} value={formatIndicator(sheet.e2sfca)}>
          <span>{text.unit}</span>
          <span className="text-foreground">
            <ClassChip value={sheet.e2sfca} breaks={breaks.e2sfca} />
          </span>
          <span>{fill(text.rank, { rank: formatRank(sheet.rank_region, sheet.n_ranked) })}</span>
        </Kpi>
        <Kpi label={text.twoSfca} value={formatIndicator(sheet.two_sfca)}>
          <span>{text.unit}</span>
          <span className="text-foreground">
            <ClassChip value={sheet.two_sfca} breaks={breaks.two_sfca} />
          </span>
        </Kpi>
        <Kpi label={text.population} value={formatInteger(sheet.population_censo_2021)}>
          <span>{fill(text.padron, { value: formatInteger(sheet.population_padron_2024) })}</span>
        </Kpi>
        <Kpi label={text.share} value={formatPercent(sheet.share_supply_outside_municipality)}>
          <span>{text.shareHint}</span>
        </Kpi>
      </dl>
    </section>
  );
}
