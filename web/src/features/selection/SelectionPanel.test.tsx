import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SelectionPanel } from "./SelectionPanel";
import { useSelection } from "./store";

vi.mock("@/lib/data/client", () => ({ useSearchLabels: () => new Map([["municipio:28007", "Alcorcón"]]) }));
vi.mock("@/features/panels/registry", () => {
  const Broken = () => {
    throw new Error("ChunkLoadError: Loading chunk 123 failed");
  };
  return { panels: { municipio: Broken, seccion: Broken, zbs: Broken, hospital: Broken } };
});

afterEach(() => {
  cleanup();
  act(() => useSelection.setState({ selection: null, source: null }));
});

describe("SelectionPanel", () => {
  it("contains a failing panel (e.g. a chunk that cannot load) and keeps the page usable", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    act(() => useSelection.getState().select({ kind: "municipio", id: "28007" }, "search"));
    render(<SelectionPanel />);

    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Cerrar/ })).toBeInTheDocument();
  });

  it("Cerrar keeps keyboard focus in the panel and announces that the selection was cleared", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    act(() => useSelection.getState().select({ kind: "municipio", id: "28007" }, "search"));
    render(<SelectionPanel />);

    const close = screen.getByRole("button", { name: /Cerrar/ });
    close.focus();
    fireEvent.click(close);

    expect(useSelection.getState().selection).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent("Selección borrada");
    expect(document.activeElement).not.toBe(document.body);
    expect(document.activeElement).toHaveTextContent("Selecciona una zona en el mapa o búscala.");
  });
});
