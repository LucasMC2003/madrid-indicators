/**
 * Shared Playwright fixtures. FROZEN contract (stage 3 T3): every spec imports `test`/`expect` from here and
 * calls `expectAccessible(page)` on each state it reaches (axe, WCAG 2.2 AA, zero serious/critical issues).
 */
import AxeBuilder from "@axe-core/playwright";
import { test as base, expect, type Page } from "@playwright/test";

/** Municipalities of the committed fixture data version (web/fixtures/data). */
export const FIXTURE = {
  withHospitals: { cmun: "28007", name: "Alcorcón" },
  withoutAccess: { cmun: "28035", name: "Carabaña" },
  section: "2800701001",
} as const;

export async function expectAccessible(page: Page, exclude: string[] = []) {
  let builder = new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]);
  for (const selector of exclude) builder = builder.exclude(selector);
  const { violations } = await builder.analyze();
  const serious = violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
}

export const test = base;
export { expect };
