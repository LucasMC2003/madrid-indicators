/**
 * End-to-end journeys of the three personas (plan stage 3, "Personas and key questions"; T7 quality gate).
 * The municipal technician's journey is keyboard-only: no pointer events at all.
 */
import type { Locator, Page } from "@playwright/test";
import { expect, expectAccessible, FIXTURE, test } from "./fixtures";

const MAX_TABS = 40;

/** Presses Tab until `target` has focus, proving it is reachable by keyboard in document order. */
async function tabTo(page: Page, target: Locator) {
  for (let i = 0; i < MAX_TABS; i += 1) {
    if (await target.evaluate((el) => el === document.activeElement)) return;
    await page.keyboard.press("Tab");
  }
  await expect(target).toBeFocused();
}

test("municipal technician, keyboard only: finds the municipality, opens its sheet, reads worst sections and neighbours", async ({
  page,
  isMobile,
}) => {
  test.skip(isMobile, "keyboard journey on desktop");
  const { name, cmun } = FIXTURE.withHospitals;
  await page.goto("/");

  const search = page.getByRole("combobox", { name: /Buscar municipio/ });
  await tabTo(page, search);
  await page.keyboard.type("alcorcon");
  await expect(page.getByRole("option", { name: new RegExp(`^${name}`) }).first()).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("status").filter({ hasText: "Seleccionada" })).toContainText(name);
  await expectAccessible(page);

  const sheetLink = page.getByRole("link", { name: `Ver ficha de ${name}` });
  await tabTo(page, sheetLink);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(new RegExp(`/municipio/${cmun}/$`));
  await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();

  await expect(page.getByRole("table", { name: /Secciones censales con menor acceso/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Comparación con municipios vecinos" })).toBeVisible();
  await expectAccessible(page);
});

test("regional planner: ranks basic health zones by access and sees dependence on other municipalities", async ({
  page,
}) => {
  await page.goto("/datos/");
  await page.getByRole("tab", { name: /Zonas básicas de salud/ }).click();
  const table = page.getByRole("table", { name: /Zonas básicas de salud/ });
  await expect(table).toBeVisible();

  const access = table.getByRole("columnheader", { name: /Accesibilidad/ });
  await access.getByRole("button").click();
  await expect(access).toHaveAttribute("aria-sort", /ascending|descending/);
  await expect(page).toHaveURL(/nivel=zbs/);
  await expect(table.getByRole("columnheader", { name: /Oferta de otros municipios/ })).toBeVisible();

  const csv = page.getByRole("link", { name: /Descargar CSV/ });
  await expect(csv).toHaveAttribute("href", /tables\/zbs\.csv$/);
  await expectAccessible(page);
});

test("analyst: compares population models on a fact sheet and checks method and sources", async ({ page }) => {
  await page.goto(`/municipio/${FIXTURE.withHospitals.cmun}/`);
  const models = page.getByRole("table", { name: /modelo de población/ });
  await expect(models).toContainText("Dasimétrico (usos del suelo)");
  await expect(page.getByTestId("data-sources")).toContainText("Catálogo Nacional de Hospitales");

  await page.getByRole("link", { name: "Metodología", exact: true }).click();
  await expect(page).toHaveURL(/\/metodologia\/$/);
  const parameters = page.getByRole("table", { name: /Parámetros/ });
  await expect(parameters.getByRole("row", { name: /Área de influencia/ })).toContainText("3,6 km");
  await expectAccessible(page);
});
