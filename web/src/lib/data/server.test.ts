import { describe, expect, it } from "vitest";
import { getFactSheet, getManifest, getSearchIndex, listMunicipalities } from "./server";

describe("build-time data loader (fixture version)", () => {
  it("reads the pinned manifest", () => {
    const manifest = getManifest();
    expect(manifest.version).toBe(process.env.NEXT_PUBLIC_DATA_VERSION ?? "fixture-28035-28007-v2");
    expect(manifest.attributions.length).toBeGreaterThan(0);
  });

  it("lists municipalities and loads their fact sheets", () => {
    expect(listMunicipalities()).toEqual(["28007", "28035"]);
    expect(getFactSheet("28035").name).toBe("Carabaña");
  });

  it("rejects codes outside the version", () => {
    expect(() => getFactSheet("28079")).toThrow(/28079/);
    expect(() => getFactSheet("../x")).toThrow(/invalid/);
  });

  it("loads the search index", () => {
    expect(getSearchIndex().entries.some((e) => e.kind === "zbs")).toBe(true);
  });
});
