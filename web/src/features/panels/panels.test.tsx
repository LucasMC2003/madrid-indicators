import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import path from "node:path";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { parseCsv } from "@/lib/csv";

const FIXTURE = path.resolve(__dirname, "../../../fixtures/data/fixture-28035-28007-v4");
const json = (relative: string) => JSON.parse(readFileSync(path.join(FIXTURE, relative), "utf8"));
const csv = (name: string) => parseCsv(readFileSync(path.join(FIXTURE, "tables", `${name}.csv`), "utf8"));

const fetchFactSheet = vi.fn();
const fetchManifest = vi.fn();
const fetchTable = vi.fn();

vi.mock("@/lib/data/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/data/client")>();
  return {
    ...actual,
    fetchFactSheet: (cmun: string) => fetchFactSheet(cmun),
    fetchManifest: () => fetchManifest(),
    fetchTable: (name: string) => fetchTable(name),
  };
});

const { panels } = await import("./registry");

beforeEach(() => {
  fetchFactSheet.mockReset().mockImplementation(async (cmun: string) => json(`sheets/municipalities/${cmun}.json`));
  fetchManifest.mockReset().mockImplementation(async () => json("manifest.json"));
  fetchTable.mockReset().mockImplementation(async (name: string) => csv(name));
});

describe("panels", () => {
  test("sección panel shows indicators, rank, population and nearest hospital", async () => {
    const Panel = panels.seccion;
    render(<Panel id="2800701001" />);
    expect(screen.getByText("Cargando datos…")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: /2800701001/ })).toBeInTheDocument();
    expect(fetchFactSheet).toHaveBeenCalledWith("28007");
    expect(screen.getByText("7,04")).toBeInTheDocument();
    expect(screen.getByText(/clase 2 de 5/)).toBeInTheDocument();
    expect(screen.getByText("46.º de 119")).toBeInTheDocument();
    expect(screen.getByText("1.233")).toBeInTheDocument();
    expect(screen.getByText(/HOSPITAL UNIVERSITARIO FUNDACION ALCORCON/)).toBeInTheDocument();
    expect(screen.getByText(/671 m/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Ficha de Alcorcón/ })).toHaveAttribute("href", expect.stringMatching(/^\/municipio\/28007\/?$/));
  });

  test("municipio panel links to the fact sheet", async () => {
    const Panel = panels.municipio;
    render(<Panel id="28035" />);
    expect(await screen.findByRole("heading", { name: "Carabaña" })).toBeInTheDocument();
    expect(screen.getByText(/Sin hospitales a menos de 3,6 km/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Ver ficha de Carabaña/ })).toHaveAttribute("href", expect.stringMatching(/^\/municipio\/28035\/?$/));
  });

  test("zbs and hospital panels read the published tables", async () => {
    const Zbs = panels.zbs;
    const { unmount } = render(<Zbs id="069" />);
    expect(await screen.findByRole("heading", { name: "Doctor Laín Entralgo" })).toBeInTheDocument();
    expect(screen.getByText("14,30")).toBeInTheDocument();
    unmount();

    const Hospital = panels.hospital;
    render(<Hospital id="hospital:CH0080" />);
    expect(await screen.findByRole("heading", { name: /FUNDACION ALCORCON/ })).toBeInTheDocument();
    expect(screen.getByText("Pública")).toBeInTheDocument();
  });

  test("an unknown id is an empty state, a failed fetch an error with retry", async () => {
    const Zbs = panels.zbs;
    const { unmount } = render(<Zbs id="999" />);
    expect(await screen.findByText(/No hay datos de esta zona/)).toBeInTheDocument();
    unmount();

    fetchFactSheet.mockReset().mockRejectedValueOnce(new Error("HTTP 500")).mockImplementation(async (cmun: string) =>
      json(`sheets/municipalities/${cmun}.json`),
    );
    const Municipio = panels.municipio;
    render(<Municipio id="28007" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("No se han podido cargar los datos.");
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByRole("heading", { name: "Alcorcón" })).toBeInTheDocument();
  });

  test.each([
    ["municipio", "28007", "Alcorcón"],
    ["seccion", "2800701001", /2800701001/],
    ["zbs", "069", "Doctor Laín Entralgo"],
  ] as const)("%s panel names every fact: no empty <dt> (WCAG 1.3.1)", async (kind, id, heading) => {
    const Panel = panels[kind];
    const { container } = render(<Panel id={id} />);
    expect(await screen.findByRole("heading", { name: heading })).toBeInTheDocument();
    const terms = [...container.querySelectorAll("dt")].map((dt) => dt.textContent?.trim());
    expect(terms.length).toBeGreaterThan(0);
    expect(terms).not.toContain("");
    expect(terms).toContain("Clase de accesibilidad");
  });
});
