import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { AccessibilityStatement } from "./AccessibilityStatement";

afterEach(cleanup);

describe("AccessibilityStatement", () => {
  it("follows the RD 1112/2018 model structure with a table of contents", () => {
    render(<AccessibilityStatement />);
    expect(screen.getByRole("heading", { level: 1, name: "Declaración de accesibilidad" })).toBeInTheDocument();
    const h2 = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    for (const name of [
      "Situación de cumplimiento",
      "Contenido no accesible",
      "Preparación de la presente declaración",
      "Observaciones y datos de contacto",
      "Procedimiento de aplicación",
    ]) {
      expect(h2).toContain(name);
    }
    const toc = screen.getByRole("navigation", { name: "En esta página" });
    expect(within(toc).getAllByRole("link")).toHaveLength(h2.length);
  });

  it("states partial conformance and the map limits with its alternatives", () => {
    render(<AccessibilityStatement />);
    expect(screen.getByText(/parcialmente conforme/)).toBeInTheDocument();
    const nonAccessible = screen.getByTestId("non-accessible");
    expect(nonAccessible).toHaveTextContent(/mapa/);
    expect(within(nonAccessible).getByRole("link", { name: /tabla de datos/ })).toHaveAttribute("href", expect.stringMatching(/^\/datos\/?$/));
    expect(within(nonAccessible).getByRole("link", { name: /búsqueda/ })).toHaveAttribute("href", "/");
  });

  it("dates the statement and names the evaluation method", () => {
    render(<AccessibilityStatement />);
    const prep = screen.getByTestId("preparation");
    expect(prep).toHaveTextContent("2 de diciembre de 2026");
    expect(prep).toHaveTextContent(/axe/);
    expect(prep).toHaveTextContent(/manual/);
  });

  it("shows the author decisions as visible placeholders", () => {
    render(<AccessibilityStatement />);
    expect(screen.getAllByText(/\[PENDIENTE: contacto del responsable\]/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/\[PENDIENTE: organismo responsable\]/).length).toBeGreaterThan(0);
  });
});
