import { describe, expect, it } from "vitest";
import type { SearchEntry } from "@/types/generated/search-index";
import { normalize, searchEntries } from "./search";

const bbox: [number, number, number, number] = [0, 0, 1, 1];
const ENTRIES: SearchEntry[] = [
  { kind: "seccion", id: "2800701001", label: "Alcorcón · Distrito 01, sección 001", cmun: "28007", bbox },
  { kind: "seccion", id: "2800701002", label: "Alcorcón · Distrito 01, sección 002", cmun: "28007", bbox },
  { kind: "zbs", id: "069", label: "ZBS Doctor Laín Entralgo", cmun: null, bbox },
  { kind: "municipio", id: "28035", label: "Carabaña", cmun: "28035", bbox },
  { kind: "municipio", id: "28007", label: "Alcorcón", cmun: "28007", bbox },
  { kind: "hospital", id: "hospital:CH0080", label: "HOSPITAL UNIVERSITARIO FUNDACION ALCORCON · Alcorcón", cmun: "28007", bbox },
];

describe("normalize", () => {
  it("lowercases, strips diacritics and collapses spaces", () => {
    expect(normalize("  Alcorcón  ")).toBe("alcorcon");
    expect(normalize("CARABAÑA")).toBe("carabana");
    expect(normalize("Laín   Entralgo")).toBe("lain entralgo");
  });
});

describe("searchEntries", () => {
  it("returns nothing for an empty query", () => {
    expect(searchEntries(ENTRIES, "   ")).toEqual([]);
  });

  it("ranks the exact municipality first, without accents", () => {
    const results = searchEntries(ENTRIES, "alcorcon");
    expect(results[0]).toMatchObject({ kind: "municipio", id: "28007" });
    expect(results.map((r) => r.id)).toEqual(["28007", "2800701001", "2800701002", "hospital:CH0080"]);
  });

  it("finds by INE code", () => {
    expect(searchEntries(ENTRIES, "28035")[0]).toMatchObject({ id: "28035" });
    expect(searchEntries(ENTRIES, "2800701002")[0]).toMatchObject({ id: "2800701002" });
  });

  it("matches word prefixes and inner substrings", () => {
    expect(searchEntries(ENTRIES, "lain")[0]).toMatchObject({ kind: "zbs", id: "069" });
    expect(searchEntries(ENTRIES, "carabaña")[0]).toMatchObject({ id: "28035" });
    expect(searchEntries(ENTRIES, "raba").map((r) => r.id)).toEqual(["28035"]);
  });

  it("ranks municipalities before ZBS before sections at the same match quality", () => {
    const entries: SearchEntry[] = [
      { kind: "seccion", id: "2801301001", label: "Sur 1", cmun: "28013", bbox },
      { kind: "zbs", id: "001", label: "Sur 2", cmun: null, bbox },
      { kind: "municipio", id: "28013", label: "Sur 3", cmun: "28013", bbox },
    ];
    expect(searchEntries(entries, "sur").map((r) => r.kind)).toEqual(["municipio", "zbs", "seccion"]);
  });

  it("limits the number of results", () => {
    expect(searchEntries(ENTRIES, "a", 2)).toHaveLength(2);
  });

  it("finds hospitals by name so they can be selected without a pointer (WCAG 2.1.1)", () => {
    expect(searchEntries(ENTRIES, "fundacion")[0]).toMatchObject({ kind: "hospital", id: "hospital:CH0080" });
  });
});
