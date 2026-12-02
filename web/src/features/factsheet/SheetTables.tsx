/** Tables of the fact sheet: sections with least access, nearest hospitals, ZBS. */
import Link from "next/link";
import factsheetCopy from "@/copy/es/factsheet.json";
import { fill } from "@/copy/fill";
import { classOf, type Breaks } from "@/lib/classes";
import { formatDistance, formatIndicator, formatInteger, formatRank, NO_DATA } from "@/lib/format";
import type { FactSheet } from "@/types/generated/fact-sheet";
import { classDistribution, lowestSections } from "./chart-data";
import { ClassChip } from "./ClassChip";
import { ownershipLabel } from "./ownership";
import { ScrollTable, td, tdNum, th, thNum } from "./ScrollTable";

const copy = { factsheet: factsheetCopy };

const SECTIONS_SHOWN = 10;
const link = "text-primary underline underline-offset-2 hover:text-primary-hover";

function SectionHeading({ id, children }: { id: string; children: string }) {
  return (
    <h2 id={id} className="text-2xl font-semibold">
      {children}
    </h2>
  );
}

export function SectionsBlock({ sheet, breaks }: { sheet: FactSheet; breaks: Breaks | undefined }) {
  const text = copy.factsheet.sections;
  const rows = lowestSections(sheet.sections, SECTIONS_SHOWN);
  const hospitals = new Map(sheet.nearest_hospitals.map((h) => [h.facility_id, h.name]));
  const distribution = breaks ? classDistribution(sheet.sections, breaks) : null;
  const caption = fill(text.caption, { shown: rows.length, total: sheet.sections.length });
  return (
    <section aria-labelledby="sections-heading" className="space-y-4">
      <SectionHeading id="sections-heading">{text.heading}</SectionHeading>
      {distribution ? (
        <div className="space-y-2 break-inside-avoid">
          <h3 className="text-lg font-semibold">{text.distribution}</h3>
          <ul className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
            {distribution.counts.map((count, i) => (
              <li key={i} className="tabular">
                <ClassChip value={breaks!.upper[i]} breaks={breaks} />: {fill(text.count, { n: formatInteger(count) })}
              </li>
            ))}
            {distribution.missing ? <li>{fill(text.missing, { n: formatInteger(distribution.missing) })}</li> : null}
          </ul>
        </div>
      ) : null}
      <ScrollTable label={caption} caption={caption}>
        <thead>
          <tr>
            <th scope="col" className={th}>{text.cols.section}</th>
            <th scope="col" className={thNum}>{text.cols.e2sfca}</th>
            <th scope="col" className={th}>{text.cols.class}</th>
            <th scope="col" className={thNum}>{text.cols.twoSfca}</th>
            <th scope="col" className={thNum}>{text.cols.rankMunicipality}</th>
            <th scope="col" className={thNum}>{text.cols.population}</th>
            <th scope="col" className={th}>{text.cols.nearest}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.section_id}>
              <th scope="row" className={`${td} text-left font-normal`}>
                <Link href={`/?sel=seccion:${s.section_id}`} className={`${link} font-mono`}>
                  {s.section_id}
                </Link>
                <span className="block text-muted-foreground">{s.label}</span>
              </th>
              <td className={tdNum}>{formatIndicator(s.e2sfca)}</td>
              <td className={td}>{breaks && classOf(s.e2sfca, breaks) !== null ? <ClassChip value={s.e2sfca} breaks={breaks} /> : NO_DATA}</td>
              <td className={tdNum}>{formatIndicator(s.two_sfca)}</td>
              <td className={tdNum}>{formatRank(s.rank_municipality, sheet.sections.length)}</td>
              <td className={tdNum}>{formatInteger(s.population)}</td>
              <td className={td}>
                <span className="tabular">{formatDistance(s.nearest_hospital_m)}</span>
                {s.nearest_hospital_id && hospitals.has(s.nearest_hospital_id) ? (
                  <span className="block text-muted-foreground">{hospitals.get(s.nearest_hospital_id)}</span>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </ScrollTable>
      <p data-no-print>
        <Link href="/datos/?nivel=secciones" className={link}>
          {text.all}
        </Link>
      </p>
    </section>
  );
}

export function HospitalsBlock({ sheet, catchmentM }: { sheet: FactSheet; catchmentM: number }) {
  const text = copy.factsheet.hospitals;
  return (
    <section aria-labelledby="hospitals-heading" className="space-y-4">
      <SectionHeading id="hospitals-heading">{text.heading}</SectionHeading>
      {sheet.nearest_hospitals.length ? (
        <ScrollTable label={text.caption} caption={text.caption}>
          <thead>
            <tr>
              <th scope="col" className={th}>{text.cols.name}</th>
              <th scope="col" className={th}>{text.cols.municipality}</th>
              <th scope="col" className={thNum}>{text.cols.beds}</th>
              <th scope="col" className={th}>{text.cols.ownership}</th>
              <th scope="col" className={th}>{text.cols.class}</th>
              <th scope="col" className={thNum}>{text.cols.distance}</th>
              <th scope="col" className={th}>{text.cols.inside}</th>
            </tr>
          </thead>
          <tbody>
            {sheet.nearest_hospitals.map((h) => (
              <tr key={h.facility_id}>
                <th scope="row" className={`${td} text-left font-normal`}>
                  <Link href={`/?sel=hospital:${h.facility_id}`} className={link}>
                    {h.name}
                  </Link>
                </th>
                <td className={td}>{h.municipality}</td>
                <td className={tdNum}>{formatInteger(h.beds)}</td>
                <td className={td}>{ownershipLabel(h.ownership)}</td>
                <td className={td}>{h.hospital_class ?? NO_DATA}</td>
                <td className={tdNum}>{formatDistance(h.distance_m)}</td>
                <td className={td}>{h.distance_m <= catchmentM ? text.yes : text.no}</td>
              </tr>
            ))}
          </tbody>
        </ScrollTable>
      ) : (
        <p>{text.empty}</p>
      )}
    </section>
  );
}

export function ZbsBlock({ sheet }: { sheet: FactSheet }) {
  const text = copy.factsheet.zbs;
  return (
    <section aria-labelledby="zbs-heading" className="space-y-4">
      <SectionHeading id="zbs-heading">{text.heading}</SectionHeading>
      <ScrollTable label={text.caption} caption={text.caption}>
        <thead>
          <tr>
            <th scope="col" className={th}>{text.cols.name}</th>
            <th scope="col" className={th}>{text.cols.code}</th>
            <th scope="col" className={thNum}>{text.cols.population}</th>
            <th scope="col" className={thNum}>{text.cols.e2sfca}</th>
            <th scope="col" className={thNum}>{text.cols.rank}</th>
          </tr>
        </thead>
        <tbody>
          {sheet.zbs.map((z) => (
            <tr key={z.zbs_code}>
              <th scope="row" className={`${td} text-left font-normal`}>
                <Link href={`/?sel=zbs:${z.zbs_code}`} className={link}>
                  {z.name}
                </Link>
              </th>
              <td className={`${td} font-mono`}>{z.zbs_code}</td>
              <td className={tdNum}>{formatInteger(z.population_est)}</td>
              <td className={tdNum}>{formatIndicator(z.e2sfca)}</td>
              <td className={tdNum}>{z.rank_region === null ? NO_DATA : `${formatInteger(z.rank_region)}.º`}</td>
            </tr>
          ))}
        </tbody>
      </ScrollTable>
    </section>
  );
}
