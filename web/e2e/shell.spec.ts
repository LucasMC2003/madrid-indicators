import { expect, expectAccessible, FIXTURE, test } from "./fixtures";

const ROUTES = ["/", "/datos/", "/metodologia/", "/accesibilidad/", "/ayuda/", `/municipio/${FIXTURE.withHospitals.cmun}/`];

for (const route of ROUTES) {
  test(`shell on ${route}: Spanish, version stamp, attributions, accessible`, async ({ page }) => {
    await page.goto(route);
    await expect(page.locator("html")).toHaveAttribute("lang", "es");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByTestId("data-version")).toHaveText("fixture-28035-28007-v4");
    await expect(page.getByTestId("site-footer")).toContainText("Fuente: INE");
    await expect(page.getByTestId("site-footer")).toContainText("línea recta");
    await expectAccessible(page);
  });
}

test("skip link moves focus to the main content", async ({ page, isMobile }) => {
  test.skip(isMobile, "keyboard journey on desktop");
  await page.goto("/datos/");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Saltar al contenido" });
  await expect(skip).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#contenido")).toBeFocused();
});

test("main navigation marks the current page", async ({ page }) => {
  await page.goto("/metodologia/");
  await expect(page.getByRole("link", { name: "Metodología", exact: true })).toHaveAttribute("aria-current", "page");
});

test("a selection in the URL is announced", async ({ page }) => {
  await page.goto(`/?sel=municipio:${FIXTURE.withHospitals.cmun}`);
  await expect(page.getByRole("status").filter({ hasText: "Seleccionada" })).toContainText(FIXTURE.withHospitals.name);
});

test("unknown fact sheet is a 404 page in Spanish", async ({ page }) => {
  const response = await page.goto("/municipio/28079/");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Página no encontrada" })).toBeVisible();
});

for (const width of [320, 375, 768, 1024, 1280]) {
  test(`sticky header never hides scrolled-to content at ${width} px (WCAG 2.4.11)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/metodologia/");
    const header = await page.locator("header[data-shell]").boundingBox();
    const padding = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop));
    const position = await page.locator("header[data-shell]").evaluate((el) => getComputedStyle(el).position);
    expect(header).not.toBeNull();
    if (position === "sticky" || position === "fixed") expect(padding).toBeGreaterThanOrEqual(Math.ceil(header!.height));
    if (width < 1280) expect(position, "a wrapped header must not stay sticky on small screens").toBe("static");
  });
}
