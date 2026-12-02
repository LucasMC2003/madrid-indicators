import { beforeEach, describe, expect, it } from "vitest";
import { useSelection } from "./store";

describe("selection store", () => {
  beforeEach(() => useSelection.setState({ selection: null, source: null }));

  it("selects with a source and clears", () => {
    useSelection.getState().select({ kind: "seccion", id: "2800701001" }, "map");
    expect(useSelection.getState()).toMatchObject({ selection: { kind: "seccion", id: "2800701001" }, source: "map" });
    useSelection.getState().clear();
    expect(useSelection.getState().selection).toBeNull();
  });
});
