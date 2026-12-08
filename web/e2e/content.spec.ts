import { readFileSync } from "node:fs";
import path from "node:path";
import type { Manifest } from "../src/types/generated/manifest";
import { expect, expectAccessible, test } from "./fixtures";

const manifest = JSON.parse(
  readFileSync(path.join(__dirname, "..", "fixtures", "data", "fixture-28035-28007-v4", "manifest.json"), "utf8"),
) as Manifest;

const PAGES = [
  { route: "/metodologia/", h1: "Metodología y fuentes" },
  { route: "/accesibilidad/", h1: "Declaración de accesibilidad" },
  { route: "/ayuda/", h1: "Cómo usar Alcance" },
] as const;

for (const { route, h1 } of PAGES) {
  test(`${route}: one h1, h2/h3 outline and a table of contents matching the h2`, async ({ page }) => {
    await page.goto(route);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(h1);
    await expect(page.locator("main h1")).toHaveCount(1);
    const levels = await page
      .locator("main article :is(h2, h3)")
      .evaluateAll((nodes) => nodes.map((n) => Number(n.tagName.slice(1))));
    expect(levels[0]).toBe(2);
    levels.forEach((level, i) => i > 0 && expect(level - levels[i - 1]).toBeLessThanOrEqual(1));
    const toc = page.getByRole("navigation", { name: "En esta página" });
    const hrefs = await toc.getByRole("link").evaluateAll((links) => links.map((a) => a.getAttribute("href")));
    const ids = await page.locator("main article h2").evaluateAll((nodes) => nodes.map((n) => `#${n.id}`));
    expect(hrefs).toEqual(ids);
    await expectAccessible(page);
  });

  test(`${route}: a table-of-contents link moves focus and scrolls to its section`, async ({ page }) => {
    await page.goto(route);
    const toc = page.getByRole("navigation", { name: "En esta página" });
    const last = toc.getByRole("link").last();
    const target = (await last.getAttribute("href"))!.slice(1);
    await last.click();
    await expect(page).toHaveURL(new RegExp(`#${target}$`));
    const heading = page.locator(`[id="${target}"]`);
    await expect(heading).toBeFocused();
    await expect(heading).toBeInViewport();
  });

  test(`${route}: reflows at 320 px without horizontal scrolling`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto(route);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    await expectAccessible(page);
  });
}

test("methodology shows every attribution text, licence and parameter of the manifest", async ({ page }) => {
  await page.goto("/metodologia/");
  const sources = page.getByRole("table", { name: /Fuentes y licencias/ });
  for (const attribution of manifest.attributions) {
    await expect(sources).toContainText(attribution.text);
    await expect(sources).toContainText(attribution.licence);
  }
  const parameters = page.getByRole("table", { name: /Parámetros/ });
  await expect(parameters.getByRole("row", { name: /Área de influencia/ })).toContainText("3,6 km");
  await expect(parameters.getByRole("row", { name: /Decaimiento gaussiano/ })).toContainText("1,8 km");
  await expect(page.getByTestId("downloads")).toContainText(manifest.version);
});

test("accessibility statement names the author, gives the contact email and the alternatives to the map", async ({ page }) => {
  await page.goto("/accesibilidad/");
  await expect(page.getByRole("link", { name: "353291005+LucasMC2003@users.noreply.github.com" })).toHaveAttribute("href", "mailto:353291005+LucasMC2003@users.noreply.github.com");
  await expect(page.locator("main")).not.toContainText("PENDIENTE");
  await expect(page.locator("main")).toContainText("Lucas Monzón Castaño");
  const nonAccessible = page.getByTestId("non-accessible");
  await expect(nonAccessible.getByRole("link", { name: /tabla de datos/ })).toHaveAttribute("href", "/datos/");
  await expectAccessible(page);
});

test("help page screenshots load", async ({ page }) => {
  await page.goto("/ayuda/");
  const images = page.locator("main article img");
  await expect(images.first()).toBeVisible();
  for (const image of await images.all()) {
    await image.scrollIntoViewIfNeeded();
    await expect.poll(() => image.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0)).toBe(true);
  }
});
