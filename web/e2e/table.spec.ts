import { expect, expectAccessible, test } from "./fixtures";

test("municipios table by default, with row links to the fact sheets", async ({ page }) => {
  await page.goto("/datos/");
  const table = page.getByRole("table", { name: /Municipios/ });
  await expect(table).toBeVisible();
  await expect(page.getByTestId("row-count")).toHaveText(/2 municipios/);
  await expect(table.getByRole("link", { name: "Alcorcón" })).toHaveAttribute("href", "/municipio/28007/");
  await expect(table.getByRole("row", { name: /Alcorcón/ })).toContainText("10,43");
  await expectAccessible(page);
});

test("switching level, sorting and filtering update the URL and the live count", async ({ page }) => {
  await page.goto("/datos/");
  await page.getByRole("tab", { name: /Secciones censales/ }).click();
  await expect(page).toHaveURL(/nivel=secciones/);
  await expect(page.getByTestId("row-count")).toHaveText(/120 secciones/);
  const table = page.getByRole("table", { name: /Secciones censales/ });
  await expect(table.locator("tbody tr")).toHaveCount(50);
  await expectAccessible(page);

  const header = table.getByRole("columnheader", { name: /Accesibilidad/ });
  await header.getByRole("button").click();
  await expect(header).toHaveAttribute("aria-sort", "ascending");
  await expect(page).toHaveURL(/orden=e2sfca/);
  await expect(table.locator("tbody tr").first()).toContainText("2803501001");

  await header.getByRole("button").click();
  await expect(header).toHaveAttribute("aria-sort", "descending");
  await expect(page).toHaveURL(/dir=desc/);
  await expect(table.locator("tbody tr").first()).toContainText("2800703021");
  await expect(page.getByTestId("row-count")).toContainText("de mayor a menor");

  await page.getByRole("searchbox", { name: /Buscar/ }).fill("carabaña");
  await expect(page.getByTestId("row-count")).toHaveText(/1 sección/);
  await expect(table.locator("tbody tr")).toHaveCount(1);
  await expect(table.getByRole("link", { name: "2803501001" })).toHaveAttribute("href", "/?sel=seccion:2803501001");
  await expectAccessible(page);

  await page.getByRole("searchbox", { name: /Buscar/ }).fill("zzz");
  await expect(page.getByText(/No hay resultados para «zzz»/)).toBeVisible();
  await expectAccessible(page);
});

test("pagination moves through the sections", async ({ page }) => {
  await page.goto("/datos/?nivel=secciones");
  await expect(page.getByText("Página 1 de 3")).toBeVisible();
  await page.getByRole("button", { name: /Siguiente/ }).click();
  await expect(page.getByText("Página 2 de 3")).toBeVisible();
  await expect(page.getByTestId("row-count")).toContainText("51–100");
});

test("state from the URL: ZBS sorted by E2SFCA descending", async ({ page }) => {
  await page.goto("/datos/?nivel=zbs&orden=e2sfca&dir=desc");
  await expect(page.getByRole("tab", { name: /Zonas básicas de salud/ })).toHaveAttribute("aria-selected", "true");
  const table = page.getByRole("table", { name: /Zonas básicas de salud/ });
  await expect(table.getByRole("columnheader", { name: /Accesibilidad/ })).toHaveAttribute("aria-sort", "descending");
  await expect(table.locator("tbody tr").first()).toContainText("Los Castillos");
  await expect(table.getByRole("link", { name: "Los Castillos" })).toHaveAttribute("href", "/?sel=zbs:147");
  await expectAccessible(page);
});

test("CSV download link resolves to the published table", async ({ page, request }) => {
  await page.goto("/datos/?nivel=zbs");
  const link = page.getByRole("link", { name: /Descargar CSV/ });
  const href = await link.evaluate((a) => (a as HTMLAnchorElement).href);
  expect(href).toContain("tables/zbs.csv");
  const response = await request.get(href);
  expect(response.status()).toBe(200);
  expect(await response.text()).toMatch(/^zbs_code,name/);
});

test("keyboard-only sort", async ({ page, isMobile }) => {
  test.skip(isMobile, "keyboard journey on desktop");
  await page.goto("/datos/");
  const button = page.getByRole("columnheader", { name: /Población \(Censo 2021\)/ }).getByRole("button");
  await button.focus();
  await expect(button).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("columnheader", { name: /Población \(Censo 2021\)/ })).toHaveAttribute("aria-sort", "ascending");
  await page.keyboard.press("Space");
  await expect(page.getByRole("columnheader", { name: /Población \(Censo 2021\)/ })).toHaveAttribute("aria-sort", "descending");
  await expect(page).toHaveURL(/orden=population_censo_2021&dir=desc/);
});

test("at 320 px the table scrolls inside its own region with a hint", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.goto("/datos/?nivel=secciones");
  const region = page.getByRole("region", { name: /Secciones censales/ });
  await expect(region).toBeVisible();
  await expect(page.getByText(/Desliza para ver más columnas/)).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  const scrolls = await region.evaluate((el) => el.scrollWidth > el.clientWidth);
  expect(scrolls).toBe(true);
  await expectAccessible(page);
});

// Both a page of rows taller than the screen and the fixture's two municipalities, shorter than it (Lighthouse CI
// measured 0.36 on /datos/ when the reserved screen of height collapsed to two rows).
for (const url of ["/datos/?nivel=secciones", "/datos/"]) {
test(`the table loads without shifting the layout: ${url}`, async ({ page }) => {
  await page.addInitScript(() => {
    (window as unknown as { __cls: number }).__cls = 0;
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries() as unknown as { value: number; hadRecentInput: boolean }[]) {
        if (!entry.hadRecentInput) (window as unknown as { __cls: number }).__cls += entry.value;
      }
    }).observe({ type: "layout-shift", buffered: true });
  });
  await page.route("**/tables/*.csv", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 400));
    await route.continue();
  });
  await page.goto(url);
  await expect(page.getByTestId("row-count")).toBeVisible();
  await page.waitForTimeout(300);
  const cls = await page.evaluate(() => (window as unknown as { __cls: number }).__cls);
  // The footer must not move at all: the same shift scored 0.06 here and 0.36 under Lighthouse CI timing.
  expect(cls).toBeLessThan(0.01);
});
}

test("paging to the last page with the keyboard keeps focus on the pager (WCAG 2.4.3)", async ({ page, isMobile }) => {
  test.skip(isMobile, "keyboard check on desktop");
  await page.goto("/datos/?nivel=secciones");
  await expect(page.getByTestId("row-count")).toHaveText(/120 secciones/);
  const next = page.getByRole("button", { name: /Siguiente/ });
  await next.focus();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Página 3 de 3")).toBeVisible();
  await expect(next).toBeFocused();
  await expect(next).toHaveAttribute("aria-disabled", "true");
  await page.keyboard.press("Enter"); // a no-op at the last page
  await expect(page.getByText("Página 3 de 3")).toBeVisible();
  // axe's target-size rule counts row links scrolled under the sticky header as undersized; audit from the top.
  await page.evaluate(() => window.scrollTo(0, 0));
  await expectAccessible(page);
});
