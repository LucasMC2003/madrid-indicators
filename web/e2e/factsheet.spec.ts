import { expect, expectAccessible, FIXTURE, test } from "./fixtures";

const ALCORCON = `/municipio/${FIXTURE.withHospitals.cmun}/`;
const CARABANA = `/municipio/${FIXTURE.withoutAccess.cmun}/`;

test("Alcorcón fact sheet: KPIs, notes, tables and charts", async ({ page }) => {
  await page.goto(ALCORCON);
  await expect(page.getByRole("heading", { level: 1, name: "Alcorcón" })).toBeVisible();

  const kpis = page.getByTestId("kpis");
  await expect(kpis).toContainText("10,43");
  await expect(kpis).toContainText("clase 2 de 5");
  await expect(kpis).toContainText("11,68");
  await expect(kpis).toContainText("1.º de 2");
  await expect(kpis).toContainText("171.576");
  await expect(kpis).toContainText("173.625");
  await expect(kpis).toContainText("67 %");

  await expect(page.getByTestId("method-note")).toContainText("línea recta");
  await expect(page.getByTestId("method-note")).toContainText("fuera de la Comunidad de Madrid");

  const hospitals = page.getByRole("table", { name: /Hospitales más cercanos/ });
  await expect(hospitals.getByRole("row", { name: /FUNDACION ALCORCON/ })).toContainText("401");
  await expect(hospitals.getByRole("row", { name: /FUNDACION ALCORCON/ })).toContainText("Pública");
  await expect(page.getByRole("table", { name: /Secciones censales con menor acceso/ })).toBeVisible();
  await expect(page.getByRole("table", { name: /Zonas básicas de salud/ })).toContainText("Los Castillos");

  const charts = page.getByRole("img");
  await expect(charts.filter({ has: page.locator("rect") })).toHaveCount(2);
  await expect(page.getByRole("img", { name: /modelo de población/ })).toBeVisible();
  await expect(page.getByRole("table", { name: /modelo de población/ })).toContainText("Dasimétrico (usos del suelo)");

  await expect(page.getByRole("link", { name: "Ver en el mapa" })).toHaveAttribute("href", "/?sel=municipio:28007");
  await expect(page.getByTestId("data-sources")).toContainText("fixture-28035-28007-v4");
  await expect(page.getByTestId("data-sources")).toContainText("Catálogo Nacional de Hospitales");
  await expectAccessible(page);
});

test("CSV links of the fact sheet resolve", async ({ page, request }) => {
  await page.goto(ALCORCON);
  const links = page.getByRole("link", { name: /Descargar CSV/ });
  expect(await links.count()).toBeGreaterThan(0);
  for (const href of await links.evaluateAll((as) => as.map((a) => (a as HTMLAnchorElement).href))) {
    const response = await request.get(href);
    expect(response.status(), href).toBe(200);
    expect(await response.text()).toContain(",");
  }
});

test("Carabaña reads sensibly with zero access", async ({ page }) => {
  await page.goto(CARABANA);
  await expect(page.getByRole("heading", { level: 1, name: "Carabaña" })).toBeVisible();
  await expect(page.getByTestId("zero-access")).toContainText("Sin hospitales a menos de 3,6 km en línea recta");
  await expect(page.getByTestId("zero-access")).toContainText("18,9 km");
  await expect(page.getByTestId("kpis")).toContainText("0,00");
  await expect(page.getByTestId("kpis")).toContainText("clase 1 de 5");
  await expect(page.getByText("Sin municipios vecinos")).toBeVisible();
  await expectAccessible(page);
});

test("print media hides navigation and shows URL and version", async ({ page }) => {
  await page.goto(ALCORCON);
  await page.emulateMedia({ media: "print" });
  await expect(page.locator("header[data-shell]")).toBeHidden();
  await expect(page.getByRole("link", { name: "Ver en el mapa" })).toBeHidden();
  const footer = page.getByTestId("print-footer");
  await expect(footer).toBeVisible();
  await expect(footer).toContainText("fixture-28035-28007-v4");
  await expect(footer).toContainText("/municipio/28007/");
  await expect(page.getByRole("table", { name: /modelo de población/ })).toBeVisible();
  await expectAccessible(page);
});

test("fact sheet reflows at 320 px", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.goto(ALCORCON);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await expectAccessible(page);
});
