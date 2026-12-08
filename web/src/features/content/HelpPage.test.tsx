import { existsSync } from "node:fs";
import path from "node:path";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import fixtureManifest from "../../../fixtures/data/fixture-28035-28007-v4/manifest.json";
import type { Manifest } from "@/types/generated/manifest";
import { HelpPage } from "./HelpPage";

const base = fixtureManifest as Manifest;

function renderPage(manifest: Manifest = base) {
  return render(<HelpPage manifest={manifest} />);
}

afterEach(cleanup);

describe("HelpPage", () => {
  it("has one h1 and a table of contents whose anchors point to h2 headings", () => {
    renderPage();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const toc = screen.getByRole("navigation", { name: "En esta página" });
    const links = within(toc).getAllByRole("link");
    const h2 = screen.getAllByRole("heading", { level: 2 });
    expect(links.length).toBe(h2.length);
    links.forEach((link, i) => {
      expect(h2[i]).toHaveAttribute("id", link.getAttribute("href")?.replace(/^#/, ""));
    });
  });

  it("reads the catchment radius from manifest.parameters", () => {
    renderPage({ ...base, parameters: { ...base.parameters, d0_m: 5000 } });
    expect(screen.getByText(/Solo cuentan los hospitales a menos de 5,0 km/)).toBeInTheDocument();
  });

  it("gives every screenshot a description and ships its image in public/", () => {
    renderPage();
    const images = screen.getAllByRole("img");
    expect(images.length).toBeGreaterThan(0);
    for (const image of images) {
      expect(image.getAttribute("alt")?.length).toBeGreaterThan(20);
      const src = decodeURIComponent(image.getAttribute("src") ?? "");
      const file = src.match(/\/ayuda\/[\w-]+\.png/)?.[0];
      expect(file, src).toBeDefined();
      expect(existsSync(path.join(__dirname, "../../../public", file!))).toBe(true);
    }
  });

  it("links to the methodology page", () => {
    renderPage();
    expect(screen.getByRole("link", { name: "Metodología y fuentes" })).toHaveAttribute("href", expect.stringMatching(/^\/metodologia\/?$/));
  });
});
