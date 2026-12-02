import { act, render, screen } from "@testing-library/react";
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

afterEach(() => act(() => useSelection.setState({ selection: null, source: null })));

describe("SelectionPanel", () => {
  it("contains a failing panel (e.g. a chunk that cannot load) and keeps the page usable", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    act(() => useSelection.getState().select({ kind: "municipio", id: "28007" }, "search"));
    render(<SelectionPanel />);

    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Cerrar/ })).toBeInTheDocument();
  });
});
