"use client";
import Link from "next/link";
import commonCopy from "@/copy/es/common.json";
import factsheetCopy from "@/copy/es/factsheet.json";
import { ClassChip } from "@/features/factsheet/ClassChip";
import { fetchManifest, fetchTable, useData } from "@/lib/data/client";
import { formatIndicator, formatInteger, formatPercent, NO_DATA } from "@/lib/format";
import { parseNumber } from "@/features/table/table-model";
import type { PanelProps } from "@/features/selection/types";
import { Facts, PanelData, PanelEmpty, panelLink } from "./PanelStates";

const copy = { common: commonCopy, factsheet: factsheetCopy };

const text = copy.factsheet;

export function ZbsPanel({ id }: PanelProps) {
  const state = useData(() => Promise.all([fetchTable("zbs"), fetchManifest()]), "zbs-table");
  return (
    <PanelData state={state}>
      {([rows, manifest]) => {
        const zbs = rows.find((r) => r.zbs_code === id);
        if (!zbs) return <PanelEmpty />;
        const e2sfca = parseNumber(zbs.e2sfca);
        const rank = parseNumber(zbs.rank_region);
        return (
          <div className="space-y-3">
            <h3 className="text-lg font-semibold">{zbs.name}</h3>
            <Facts
              items={[
                [text.zbs.cols.code, <span key="c" className="font-mono">{zbs.zbs_code}</span>],
                [text.kpi.e2sfca, formatIndicator(e2sfca)],
                [text.panel.accessClass, <ClassChip key="k" value={e2sfca} breaks={manifest.class_breaks.e2sfca} />],
                [text.kpi.twoSfca, formatIndicator(parseNumber(zbs.two_sfca))],
                [text.panel.rankRegion, rank === null ? NO_DATA : `${formatInteger(rank)}.º`],
                [text.panel.populationEst, formatInteger(parseNumber(zbs.population_est))],
                [text.panel.padron2019, formatInteger(parseNumber(zbs.population_padron_2019))],
                [text.panel.share, formatPercent(parseNumber(zbs.share_supply_outside_municipality))],
              ]}
            />
            <p className="text-sm text-muted-foreground">{copy.common.glossary.e2sfcaUnit}</p>
            <Link href="/datos/?nivel=zbs" className={panelLink}>
              {text.panel.table}
            </Link>
          </div>
        );
      }}
    </PanelData>
  );
}
