/** Choropleth classes from the manifest's Fisher-Jenks breaks. FROZEN contract (stage 3 T3). */
import { formatIndicator } from "./format";

export interface Breaks {
  min: number;
  upper: number[];
}

/** 1-based class of ``value`` (upper bounds inclusive; values above the last bound fall in the last class). */
export function classOf(value: number | null | undefined, breaks: Breaks): number | null {
  if (value === null || value === undefined || Number.isNaN(value)) return null;
  const index = breaks.upper.findIndex((bound) => value <= bound);
  return index === -1 ? breaks.upper.length : index + 1;
}

/** Legend labels "a – b" per class, in Spanish number format. */
export function classLabels(breaks: Breaks): string[] {
  const lower = [breaks.min, ...breaks.upper.slice(0, -1)];
  return breaks.upper.map((upper, i) => `${formatIndicator(lower[i])} – ${formatIndicator(upper)}`);
}
