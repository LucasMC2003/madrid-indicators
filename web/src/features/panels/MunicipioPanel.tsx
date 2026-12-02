"use client";
import Link from "next/link";
import commonCopy from "@/copy/es/common.json";
import factsheetCopy from "@/copy/es/factsheet.json";
import { fill } from "@/copy/fill";
import { isWithoutAccess } from "@/features/factsheet/chart-data";
import { ClassChip } from "@/features/factsheet/ClassChip";
import { fetchFactSheet, fetchManifest, useData } from "@/lib/data/client";
import { formatIndicator, formatInteger, formatPercent, formatRank } from "@/lib/format";
import type { PanelProps } from "@/features/selection/types";
import { Facts, PanelData, panelLink } from "./PanelStates";

const copy = { common: commonCopy, factsheet: factsheetCopy };

const text = copy.factsheet;
export const catchmentOf = (parameters: Record<string, number | string>) => Number(parameters.d0_m) || 3600;

export function MunicipioPanel({ id }: PanelProps) {
  const state = useData(() => Promise.all([fetchFactSheet(id), fetchManifest()]), `municipio:${id}`);
  return (
    <PanelData state={state}>
      {([sheet, manifest]) => (
        <div className="space-y-3">
          <h3 className="text-lg font-semibold">{sheet.name}</h3>
          {isWithoutAccess(sheet.nearest_hospitals, catchmentOf(manifest.parameters)) ? (
            <p className="text-sm font-semibold">{text.notes.zeroAccess}</p>
          ) : null}
          <Facts
            items={[
              [text.kpi.e2sfca, formatIndicator(sheet.e2sfca)],
              [text.panel.accessClass, <ClassChip key="c" value={sheet.e2sfca} breaks={manifest.class_breaks.e2sfca} />],
              [text.kpi.twoSfca, formatIndicator(sheet.two_sfca)],
              [text.panel.rankRegion, formatRank(sheet.rank_region, sheet.n_ranked)],
              [text.panel.population, formatInteger(sheet.population_censo_2021)],
              [text.panel.share, formatPercent(sheet.share_supply_outside_municipality)],
            ]}
          />
          <p className="text-sm text-muted-foreground">{copy.common.glossary.e2sfcaUnit}</p>
          <Link href={`/municipio/${sheet.cmun}/`} className={panelLink}>
            {fill(text.panel.sheet, { name: sheet.name })}
          </Link>
        </div>
      )}
    </PanelData>
  );
}
