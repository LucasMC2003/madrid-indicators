/**
 * Hex values of DESIGN.md §2 for code that cannot read CSS variables (MapLibre styles, SVG charts).
 * FROZEN contract (stage 3 T3); tokens.test.ts checks each value against DESIGN.md.
 */
export const TOKENS = {
  "ink-950": "#0B1F2A",
  "ink-800": "#24343D",
  "ink-600": "#4A5862",
  "ink-500": "#6B7880",
  "ink-200": "#D5DCDF",
  white: "#FFFFFF",
  "petrol-700": "#0E5A72",
  "map-land": "#F2F1EE",
  "map-water": "#C9D6DD",
  "map-park": "#E3E9DF",
  "map-road": "#FFFFFF",
  "map-nodata-bg": "#ECEEEF",
  "seq-1": "#FEE838",
  "seq-2": "#BCAE6C",
  "seq-3": "#7D7C78",
  "seq-4": "#434E6C",
  "seq-5": "#00224E",
  "pop-1": "#FDE725",
  "pop-2": "#7AD151",
  "pop-3": "#22A884",
  "pop-4": "#2A788E",
  "pop-5": "#414487",
  "pop-6": "#440154",
} as const;

/** Sequential cividis palette for k classes (k ≤ 5): evenly spread over the 5 tokens, light to dark. */
export function sequentialPalette(k: number): string[] {
  const all = [TOKENS["seq-1"], TOKENS["seq-2"], TOKENS["seq-3"], TOKENS["seq-4"], TOKENS["seq-5"]];
  if (k >= all.length) return all;
  if (k <= 1) return [all[all.length - 1]];
  return Array.from({ length: k }, (_, i) => all[Math.round((i * (all.length - 1)) / (k - 1))]);
}

export const POPULATION_BANDS = [
  { band: "10-49", label: "10 – 49", color: TOKENS["pop-1"] },
  { band: "50-99", label: "50 – 99", color: TOKENS["pop-2"] },
  { band: "100-249", label: "100 – 249", color: TOKENS["pop-3"] },
  { band: "250-499", label: "250 – 499", color: TOKENS["pop-4"] },
  { band: "500-999", label: "500 – 999", color: TOKENS["pop-5"] },
  { band: "1000+", label: "1.000 o más", color: TOKENS["pop-6"] },
] as const;
