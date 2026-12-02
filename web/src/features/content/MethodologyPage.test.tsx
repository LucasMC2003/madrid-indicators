import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import fixtureManifest from "../../../fixtures/data/fixture-28035-28007-v3/manifest.json";
import type { Manifest } from "@/types/generated/manifest";
import { MethodologyPage } from "./MethodologyPage";

const base = fixtureManifest as Manifest;

/** A manifest that differs from the fixture so hard-coded values would fail the tests. */
const altered: Manifest = {
  ...base,
  version: "20991231-abcdefabcdef",
  parameters: { ...base.parameters, d0_m: 5000, beta_m: 2500, k: 4, nuevo_parametro: "x-1" },
  data_dates: { ...base.data_dates, catastro: "2026-03-15" },
  disclosure: { ...base.disclosure, rounding_base: 10, min_population: 20 },
  attributions: [
    ...base.attributions,
    { source: "Fuente de prueba", text: "Texto de atribución de prueba.", licence: "Licencia X", url: null },
  ],
};

function renderPage(manifest: Manifest = base) {
  return render(<MethodologyPage manifest={manifest} />);
}

afterEach(cleanup);

describe("MethodologyPage", () => {
  it("has one h1 and a table of contents whose anchors point to h2 headings", () => {
    renderPage();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const toc = screen.getByRole("navigation", { name: "En esta página" });
    const links = within(toc).getAllByRole("link");
    const h2 = screen.getAllByRole("heading", { level: 2 });
    expect(links.length).toBe(h2.length);
    links.forEach((link, i) => {
      const id = link.getAttribute("href")?.replace(/^#/, "") ?? "";
      expect(h2[i]).toHaveAttribute("id", id);
      expect(link).toHaveTextContent(h2[i].textContent ?? "");
    });
  });

  it("states both indicators with their formulas and a plain-language explanation", () => {
    renderPage();
    expect(screen.getByRole("heading", { level: 3, name: /camas por 1\.000 habitantes \(2SFCA\)/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 3, name: /accesibilidad hospitalaria \(E2SFCA\)/i })).toBeInTheDocument();
    expect(screen.getAllByText(/En palabras/).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByTestId("formula-decay")).toHaveTextContent("W(d) = exp(−d² / (2β²))");
  });

  it("reads the parameters table from manifest.parameters", () => {
    renderPage(altered);
    const table = screen.getByRole("table", { name: /Parámetros/ });
    expect(within(table).getAllByRole("columnheader").length).toBeGreaterThanOrEqual(2);
    const row = (label: RegExp) => within(table).getByRole("row", { name: label });
    expect(row(/Área de influencia/)).toHaveTextContent("5,0 km");
    expect(row(/Decaimiento gaussiano/)).toHaveTextContent("2,5 km");
    expect(row(/Hospitales más cercanos/)).toHaveTextContent("4");
    expect(row(/nuevo_parametro/)).toHaveTextContent("x-1");
  });

  it("reads the disclosure rules from manifest.disclosure", () => {
    renderPage(altered);
    const limits = screen.getByTestId("disclosure-rules");
    expect(limits).toHaveTextContent("múltiplos de 10");
    expect(limits).toHaveTextContent("menos de 20 habitantes");
    expect(limits).toHaveTextContent("250 m");
  });

  it("lists every attribution of the manifest with its licence and data date", () => {
    renderPage(altered);
    const table = screen.getByRole("table", { name: /Fuentes y licencias/ });
    for (const attribution of altered.attributions) {
      expect(within(table).getByText(attribution.text)).toBeInTheDocument();
      expect(within(table).getAllByText(attribution.licence).length).toBeGreaterThan(0);
    }
    expect(within(table).getByRole("row", { name: /Catastro/ })).toHaveTextContent("15-03-2026");
  });

  it("records the publisher's terms page or marks it pending", () => {
    renderPage(altered);
    const table = screen.getByRole("table", { name: /Fuentes y licencias/ });
    const unknown = within(table).getByRole("row", { name: /Fuente de prueba/ });
    expect(unknown).toHaveTextContent("pendiente de verificar");
    const osm = within(table).getByRole("row", { name: /OpenStreetMap/ });
    expect(within(osm).getByRole("link", { name: /openstreetmap\.org\/copyright/ })).toBeInTheDocument();
    expect(osm).toHaveTextContent("02-12-2026");
  });

  it("explains the downloads with the data version and the checksums of the manifest", () => {
    renderPage(altered);
    const downloads = screen.getByTestId("downloads");
    expect(downloads).toHaveTextContent("20991231-abcdefabcdef");
    const csv = base.files.find((f) => f.path === "tables/sections.csv");
    expect(csv).toBeDefined();
    expect(downloads).toHaveTextContent(csv!.sha256);
    expect(within(downloads).getByRole("link", { name: "tables/sections.csv" })).toHaveAttribute(
      "href",
      expect.stringContaining("tables/sections.csv"),
    );
  });

  it("uses the official glossary terms in a definition list", () => {
    const { container } = renderPage();
    const terms = [...container.querySelectorAll("dl dt")].map((dt) => dt.textContent);
    for (const term of ["municipio", "sección censal", "zona básica de salud (ZBS)", "población estimada (modelo)", "distancia en línea recta"]) {
      expect(terms).toContain(term);
    }
  });

  it("every table has a caption and scoped headers", () => {
    const { container } = renderPage();
    const tables = container.querySelectorAll("table");
    expect(tables.length).toBeGreaterThan(0);
    tables.forEach((table) => {
      expect(table.querySelector("caption")).not.toBeNull();
      table.querySelectorAll("th").forEach((th) => expect(th).toHaveAttribute("scope"));
    });
  });
});
