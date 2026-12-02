import type { Page } from "@playwright/test";
import { expect, expectAccessible, FIXTURE, test } from "./fixtures";

const map = (page: Page) => page.getByTestId("map");
const waitForMap = async (page: Page) => expect(map(page)).toHaveAttribute("data-state", "ready", { timeout: 20_000 });

test("map loads the indicator tiles without a basemap and shows legend and method note", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Mapa de accesibilidad hospitalaria" })).toBeVisible();
  await waitForMap(page);
  await expect(page.locator("[data-testid=map] canvas")).toBeVisible();
  await expect(page.getByTestId("method-note")).toContainText("línea recta, área de influencia 3,6 km");
  const legend = page.getByTestId("map-legend");
  await expect(legend).toContainText("Accesibilidad hospitalaria (E2SFCA)");
  await expect(legend).toContainText("0,00 – 6,02");
  await expect(legend).toContainText("Sin datos");
  await expectAccessible(page);
});

test("switching the layer updates capa in the URL and the legend", async ({ page }) => {
  await page.goto("/");
  await waitForMap(page);
  await page.getByRole("radio", { name: "Población estimada (modelo)" }).click();
  await expect(page).toHaveURL(/capa=poblacion/);
  await expect(page.getByTestId("map-legend")).toContainText("No se publican celdas con menos de 10 habitantes");
  await page.getByRole("checkbox", { name: "Zonas básicas de salud" }).click();
  await expect(page).toHaveURL(/zbs=1/);
  await page.getByRole("radio", { name: "Accesibilidad (E2SFCA)" }).click();
  await expect(page).not.toHaveURL(/capa=/);
  await expectAccessible(page);
});

test("search «Alcorcon» selects the municipality and announces it", async ({ page }) => {
  await page.goto("/");
  await waitForMap(page);
  const box = page.getByRole("combobox", { name: /Buscar municipio/ });
  await box.fill("alcorcon");
  const option = page.getByRole("option", { name: new RegExp(`^${FIXTURE.withHospitals.name}`) }).first();
  await expect(option).toBeVisible();
  await expectAccessible(page);
  await box.press("Enter");
  await expect(page).toHaveURL(new RegExp(`sel=municipio%3A${FIXTURE.withHospitals.cmun}`));
  await expect(page.getByRole("status").filter({ hasText: "Seleccionada" })).toContainText(FIXTURE.withHospitals.name);
  await expectAccessible(page);
});

test("a hospital can be found and selected with the keyboard alone (WCAG 2.1.1)", async ({ page }) => {
  await page.goto("/");
  await waitForMap(page);
  const box = page.getByRole("combobox", { name: /Buscar municipio/ });
  await box.focus();
  await page.keyboard.type("fundacion alcorcon");
  await expect(page.getByRole("option", { name: /FUNDACION ALCORCON/ }).first()).toContainText("Hospital");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/sel=hospital%3Ahospital%3ACH0080/);
  await expect(page.getByRole("status").filter({ hasText: "Seleccionad" })).toContainText("FUNDACION ALCORCON");
  await expectAccessible(page);
});

test("search without results says so", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("combobox", { name: /Buscar municipio/ }).fill("zzzz");
  await expect(page.getByText("No hay resultados para «zzzz»")).toBeVisible();
  await expectAccessible(page);
});

test("zoom buttons work from the keyboard and write the view to the URL", async ({ page, isMobile }) => {
  test.skip(isMobile, "keyboard journey on desktop");
  await page.goto("/?z=9&lat=40.35&lon=-3.8");
  await waitForMap(page);
  const zoomIn = page.getByRole("button", { name: "Acercar" });
  const box = await zoomIn.boundingBox();
  expect(box?.width).toBeGreaterThanOrEqual(40);
  await zoomIn.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/z=10(&|$)/);
  await page.getByRole("button", { name: "Alejar" }).focus();
  await page.keyboard.press("Space");
  await expect(page).toHaveURL(/z=9(&|$)/);
});

test("a URL with sel= restores the selection and the layer", async ({ page }) => {
  await page.goto(`/?capa=two_sfca&sel=seccion:${FIXTURE.section}`);
  await waitForMap(page);
  await expect(page.getByRole("radio", { name: "Camas por 1.000 hab. (2SFCA)" })).toBeChecked();
  await expect(page.getByRole("status").filter({ hasText: "Seleccionada" })).toContainText("sección 001");
  await expect(page).toHaveURL(/sel=seccion%3A2800701001/);
  await expectAccessible(page);
});

test("clicking the map selects a feature", async ({ page }) => {
  await page.goto(`/?z=13&lat=40.3496&lon=-3.8365`);
  await waitForMap(page);
  const box = await map(page).boundingBox();
  if (!box) throw new Error("no map");
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page).toHaveURL(/sel=(hospital|seccion)%3A/);
});

test("reflows at 320 px without horizontal scroll", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/");
  await waitForMap(page);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await expect(page.getByRole("button", { name: "Acercar" })).toBeVisible();
  await expectAccessible(page);
});

test("tile failure shows the error state with table and fact-sheet links", async ({ page }) => {
  await page.route("**/tiles/indicators.pmtiles", (route) => route.abort());
  await page.goto("/");
  await expect(map(page)).toHaveAttribute("data-state", "error", { timeout: 20_000 });
  const alert = page.getByTestId("map-error");
  await expect(alert).toContainText("No se ha podido cargar el mapa.");
  await expect(alert.getByRole("link", { name: "Ver como tabla" })).toHaveAttribute("href", "/datos/");
  await expect(alert.getByRole("button", { name: "Reintentar" })).toBeVisible();
  await expectAccessible(page);
});

test("manifest failure offers retry and the table, and retry recovers", async ({ page }) => {
  let fail = true;
  await page.route("**/manifest.json", (route) => (fail ? route.abort() : route.continue()));
  await page.goto("/");
  const alert = page.getByTestId("map-error");
  await expect(alert).toContainText("No se ha podido cargar el mapa.");
  await expect(alert.getByRole("link", { name: "Ver como tabla" })).toHaveAttribute("href", "/datos/");
  await expectAccessible(page);
  fail = false;
  await alert.getByRole("button", { name: "Reintentar" }).click();
  await expect(page.getByTestId("map-legend")).toBeVisible();
});

test("the focused map canvas draws its focus ring inside its clipped container (WCAG 2.4.7)", async ({ page, isMobile }) => {
  test.skip(isMobile, "keyboard journey on desktop");
  await page.goto("/");
  await expect(map(page)).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
  const canvas = page.locator(".maplibregl-canvas");
  await canvas.focus();
  const ring = await canvas.evaluate((el) => {
    const style = getComputedStyle(el);
    const inner = getComputedStyle(el.closest(".maplibregl-map")!, "::after");
    return { width: parseFloat(style.outlineWidth), offset: parseFloat(style.outlineOffset), inner: inner.borderTopColor };
  });
  expect(ring.width).toBeGreaterThanOrEqual(2);
  expect(ring.offset + ring.width).toBeLessThanOrEqual(0);
  expect(ring.inner).toBe("rgb(255, 255, 255)");
});

test("the hover tooltip can be dismissed with Escape without moving the pointer (WCAG 1.4.13)", async ({ page, isMobile }) => {
  test.skip(isMobile, "hover needs a pointer");
  await page.goto("/");
  await waitForMap(page);
  await page.getByRole("combobox", { name: /Buscar municipio/ }).fill("alcorcon");
  await page.getByRole("combobox", { name: /Buscar municipio/ }).press("Enter");
  const canvas = page.locator("[data-testid=map] canvas");
  const box = (await canvas.boundingBox())!;
  const tooltip = page.getByTestId("map-tooltip");
  await expect(async () => {
    await page.mouse.move(box.x + box.width / 2 + 1, box.y + box.height / 2);
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await expect(tooltip).toBeVisible({ timeout: 500 });
  }).toPass({ timeout: 10_000 });
  await page.keyboard.press("Escape");
  await expect(tooltip).toBeHidden();
});
