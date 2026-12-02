"use client";
import Link from "next/link";
import commonCopy from "@/copy/es/common.json";
import factsheetCopy from "@/copy/es/factsheet.json";
import { fill } from "@/copy/fill";
import { ClassChip } from "@/features/factsheet/ClassChip";
import { fetchFactSheet, fetchManifest, fetchTable, useData } from "@/lib/data/client";
import { formatDistance, formatIndicator, formatInteger, formatPercent, formatRank, NO_DATA } from "@/lib/format";
import type { PanelProps } from "@/features/selection/types";
import { Facts, PanelData, PanelEmpty, panelLink } from "./PanelStates";

const copy = { common: commonCopy, factsheet: factsheetCopy };

const text = copy.factsheet;

export function SeccionPanel({ id }: PanelProps) {
  const cmun = id.slice(0, 5);
  const state = useData(
    () => Promise.all([fetchFactSheet(cmun), fetchManifest(), fetchTable("facilities")]),
    `seccion:${id}`,
  );
  return (
    <PanelData state={state}>
      {([sheet, manifest, facilities]) => {
        const section = sheet.sections.find((s) => s.section_id === id);
        if (!section) return <PanelEmpty />;
        const hospitalId = section.nearest_hospital_id;
        const hospital =
          sheet.nearest_hospitals.find((h) => h.facility_id === hospitalId)?.name ??
          facilities.find((f) => f.facility_id === hospitalId)?.name ??
          null;
        return (
          <div className="space-y-3">
            <h3 className="text-lg font-semibold">
              <span className="font-mono">{section.section_id}</span>
              <span className="block text-base font-normal text-muted-foreground">
                {section.label} · {sheet.name}
              </span>
            </h3>
            <Facts
              items={[
                [text.kpi.e2sfca, formatIndicator(section.e2sfca)],
                [text.panel.accessClass, <ClassChip key="c" value={section.e2sfca} breaks={manifest.class_breaks.e2sfca} />],
                [text.kpi.twoSfca, formatIndicator(section.two_sfca)],
                [text.panel.rankMunicipality, formatRank(section.rank_municipality, sheet.sections.length)],
                [text.panel.rankRegion, section.rank_region === null ? NO_DATA : `${formatInteger(section.rank_region)}.º`],
                [text.panel.population, formatInteger(section.population)],
                [text.panel.share, formatPercent(section.share_supply_outside_municipality)],
              ]}
            />
            <div className="text-sm">
              <p className="text-muted-foreground">{text.panel.nearest}</p>
              <p>
                {hospital ?? NO_DATA} <span className="tabular">({formatDistance(section.nearest_hospital_m)})</span>
              </p>
            </div>
            <p className="text-sm text-muted-foreground">{copy.common.glossary.e2sfcaUnit}</p>
            <Link href={`/municipio/${sheet.cmun}/`} className={panelLink}>
              {fill(text.panel.sheetOf, { name: sheet.name })}
            </Link>
          </div>
        );
      }}
    </PanelData>
  );
}
