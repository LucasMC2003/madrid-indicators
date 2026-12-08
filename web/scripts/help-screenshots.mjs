/**
 * Captures the screenshots of the help page (`/ayuda/`) into `public/ayuda/`.
 *
 * Run it against a build with the real data, served on BASE_URL (default http://localhost:4173):
 *   DATA_DIR=../../data/public DATA_VERSION=<version> BASEMAP_FILE=<pmtiles> pnpm build && pnpm serve
 *   node scripts/help-screenshots.mjs
 * The images show the data version of that build: re-run it after publishing a new version.
 */
import { mkdirSync } from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:4173";
const OUT = path.join(import.meta.dirname, "..", "public", "ayuda");
const EXAMPLE = { cmun: "28065", name: "Getafe", section: /Getafe · Distrito 01, sección/ };

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ channel: process.env.CI ? undefined : "chrome" });
const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, locale: "es-ES" });
const shot = (name, target = page) => target.screenshot({ path: path.join(OUT, `${name}.png`) });

async function openMap(url = "/") {
  await page.goto(`${BASE_URL}${url}`);
  await page.getByTestId("map-legend").waitFor();
  await page.waitForTimeout(2500); // tiles and basemap finish painting
}

async function search(query, option) {
  const box = page.getByRole("combobox", { name: /Buscar municipio/ });
  await box.fill(query);
  const pattern = option instanceof RegExp ? option : new RegExp(`^${option}`);
  await page.getByRole("option", { name: pattern }).first().waitFor();
}

// 1. Search box with results.
await openMap();
await search(EXAMPLE.name, EXAMPLE.name);
await shot("01-buscar");

// 2. Panel of the selected municipality, with the map centred on it.
await page.getByRole("combobox", { name: /Buscar municipio/ }).press("Enter");
await page.getByRole("status").filter({ hasText: "Seleccionada" }).waitFor();
await page.waitForTimeout(2500);
await shot("02-panel-municipio");

// 3. Whole region and legend.
await openMap();
await shot("03-mapa-leyenda");

// 4. Panel of one census section.
await search(EXAMPLE.name, EXAMPLE.section);
await page.getByRole("option", { name: EXAMPLE.section }).first().click();
await page.getByRole("status").filter({ hasText: "Seleccionada" }).waitFor();
await page.waitForTimeout(2500);
await shot("04-panel-seccion");

// 5. Table of municipalities sorted by accessibility, highest first.
await page.goto(`${BASE_URL}/datos/?nivel=municipios&orden=e2sfca&dir=desc`);
await page.getByTestId("row-count").waitFor();
await page.waitForTimeout(1000);
await shot("05-tabla");

// 6. Municipal fact sheet: header and main indicators.
await page.goto(`${BASE_URL}/municipio/${EXAMPLE.cmun}/`);
await page.getByRole("heading", { level: 1 }).waitFor();
await shot("06-ficha");

// 7. Fact sheet: comparison with the neighbouring municipalities.
const neighbours = page.locator("section").filter({ has: page.getByRole("heading", { name: "Comparación con municipios vecinos" }) });
await neighbours.scrollIntoViewIfNeeded();
await shot("07-vecinos", neighbours);

await browser.close();
console.log(`Screenshots written to ${OUT}`);
