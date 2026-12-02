import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { SelectionUrlSync } from "./SelectionUrlSync";
import { useSelection } from "./store";

afterEach(() => {
  act(() => useSelection.setState({ selection: null, source: null }));
  window.history.replaceState(null, "", "/");
});

describe("SelectionUrlSync", () => {
  it("drops a selection left over from an earlier visit when the URL has none", () => {
    act(() => useSelection.getState().select({ kind: "municipio", id: "28007" }, "search"));
    window.history.replaceState({ keep: 1 }, "", "/?capa=two_sfca");

    render(<SelectionUrlSync />);

    expect(useSelection.getState().selection).toBeNull();
    expect(window.location.search).toBe("?capa=two_sfca");
    expect(window.history.state).toEqual({ keep: 1 });
  });

  it("restores the selection from the URL", () => {
    window.history.replaceState(null, "", "/?sel=seccion:2800701001");
    render(<SelectionUrlSync />);
    expect(useSelection.getState()).toMatchObject({ selection: { kind: "seccion", id: "2800701001" }, source: "url" });
  });
});
