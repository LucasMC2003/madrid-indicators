/** Data mapping for the fact-sheet charts and tables (pure, unit-tested). */
import factsheetCopy from "@/copy/es/factsheet.json";
import { classOf, type Breaks } from "@/lib/classes";
import type { FactSheet, SectionSummary } from "@/types/generated/fact-sheet";

const copy = { factsheet: factsheetCopy };

export interface ChartRow {
  key: string;
  label: string;
  values: (number | null)[];
  highlight?: boolean;
}

export const MODEL_ORDER = [
  "dasymetric_landuse",
  "dasymetric_dwellings",
  "kmeans",
  "schac2",
  "centroid",
  "weighted_centroid",
] as const;

const modelNames: Record<string, string> = copy.factsheet.models.names;

export interface ModelRow {
  key: string;
  label: string;
  value: number | null;
  isBase: boolean;
}

/** The six population models in a fixed order (then any extra key); missing or null → not computed. */
export function modelRows(models: Record<string, number | null>, base: string): ModelRow[] {
  const extra = Object.keys(models).filter((key) => !(MODEL_ORDER as readonly string[]).includes(key));
  return [...MODEL_ORDER, ...extra].map((key) => ({
    key,
    label: modelNames[key] ?? key,
    value: models[key] ?? null,
    isBase: key === base,
  }));
}

/** Sections by E2SFCA ascending (least access first), missing values last; new array. */
export function lowestSections<T extends Pick<SectionSummary, "e2sfca" | "section_id">>(sections: readonly T[], n: number): T[] {
  return [...sections]
    .sort((a, b) => {
      if (a.e2sfca === null || b.e2sfca === null) return a.e2sfca === b.e2sfca ? 0 : a.e2sfca === null ? 1 : -1;
      return a.e2sfca - b.e2sfca || a.section_id.localeCompare(b.section_id);
    })
    .slice(0, n);
}

type ComparisonInput = Pick<FactSheet, "cmun" | "name" | "e2sfca" | "two_sfca"> & {
  sections: readonly Pick<SectionSummary, "section_id" | "label" | "e2sfca" | "two_sfca">[];
};

/** Municipality (highlighted) followed by its ``n`` sections with least access: [E2SFCA, 2SFCA]. */
export function comparisonRows(sheet: ComparisonInput, n = 5): ChartRow[] {
  const sections = lowestSections(
    sheet.sections.filter((s) => s.e2sfca !== null),
    n,
  );
  return [
    { key: sheet.cmun, label: sheet.name, values: [sheet.e2sfca, sheet.two_sfca], highlight: true },
    ...sections.map((s) => ({ key: s.section_id, label: `${s.section_id} · ${s.label}`, values: [s.e2sfca, s.two_sfca] })),
  ];
}

/** Number of sections per class (index 0 = class 1) and without value. */
export function classDistribution(
  sections: readonly Pick<SectionSummary, "e2sfca">[],
  breaks: Breaks,
): { counts: number[]; missing: number } {
  const counts = breaks.upper.map(() => 0);
  let missing = 0;
  for (const section of sections) {
    const n = classOf(section.e2sfca, breaks);
    if (n === null) missing += 1;
    else counts[n - 1] += 1;
  }
  return { counts, missing };
}

/** Axis maximum rounded up to 1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8 or 10 × a power of ten. */
export function niceMax(value: number): number {
  if (!(value > 0)) return 1;
  const power = 10 ** Math.floor(Math.log10(value));
  const step = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((s) => s * power >= value) ?? 10;
  return Number((step * power).toPrecision(6));
}

/** True when no hospital lies within the catchment radius. */
export function isWithoutAccess(hospitals: readonly { distance_m: number }[], catchmentM: number): boolean {
  return hospitals.every((h) => h.distance_m > catchmentM);
}
