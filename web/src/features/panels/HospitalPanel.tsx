"use client";
import Link from "next/link";
import factsheetCopy from "@/copy/es/factsheet.json";
import { fill } from "@/copy/fill";
import { ownershipLabel } from "@/features/factsheet/ownership";
import { fetchTable, useData } from "@/lib/data/client";
import { formatInteger, NO_DATA } from "@/lib/format";
import { parseNumber } from "@/features/table/table-model";
import type { PanelProps } from "@/features/selection/types";
import { Facts, PanelData, PanelEmpty, panelLink } from "./PanelStates";

const copy = { factsheet: factsheetCopy };

const text = copy.factsheet.panel;

export function HospitalPanel({ id }: PanelProps) {
  const state = useData(() => fetchTable("facilities"), "facilities-table");
  return (
    <PanelData state={state}>
      {(rows) => {
        const hospital = rows.find((r) => r.facility_id === id);
        if (!hospital) return <PanelEmpty />;
        const beds = parseNumber(hospital.beds);
        return (
          <div className="space-y-3">
            <h3 className="text-lg font-semibold">{hospital.name}</h3>
            {beds === null ? <p className="text-sm">{text.noBeds}</p> : null}
            <Facts
              items={[
                [text.municipality, hospital.municipality || NO_DATA],
                [text.beds, formatInteger(beds)],
                [text.ownership, ownershipLabel(hospital.ownership)],
                [text.class, hospital.hospital_class || NO_DATA],
              ]}
            />
            {hospital.cmun ? (
              <Link href={`/municipio/${hospital.cmun}/`} className={panelLink}>
                {fill(text.sheetOf, { name: hospital.municipality })}
              </Link>
            ) : null}
          </div>
        );
      }}
    </PanelData>
  );
}
