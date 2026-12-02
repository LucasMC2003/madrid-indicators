import { describe, expect, it } from "vitest";
import { DEFAULT_MAP_STATE, parseMapUrlState, parseTableUrlState, serializeMapUrlState, serializeTableUrlState } from "./url-state";

describe("map URL state", () => {
  it("parses defaults from an empty query", () => {
    expect(parseMapUrlState("")).toEqual(DEFAULT_MAP_STATE);
  });

  it("round-trips layer, ZBS outlines, selection and view", () => {
    const state = {
      capa: "poblacion" as const,
      zbs: true,
      sel: { kind: "seccion" as const, id: "2800701001" },
      view: { z: 12.5, lat: 40.345678, lon: -3.823456 },
    };
    const query = serializeMapUrlState(state);
    expect(query).toBe("capa=poblacion&zbs=1&sel=seccion%3A2800701001&z=12.5&lat=40.34568&lon=-3.82346");
    expect(parseMapUrlState(query)).toEqual({ ...state, view: { z: 12.5, lat: 40.34568, lon: -3.82346 } });
  });

  it("omits defaults when serializing", () => {
    expect(serializeMapUrlState(DEFAULT_MAP_STATE)).toBe("");
  });

  it.each([
    "capa=nope",
    "sel=seccion:123",
    "sel=municipio:99999",
    "sel=zbs:12",
    "sel=desconocido:1",
    "z=abc&lat=1&lon=2",
    "z=30&lat=40&lon=-3",
    "z=10&lat=95&lon=-3",
  ])("ignores invalid values (%s)", (query) => {
    const parsed = parseMapUrlState(query);
    expect(parsed.capa).toBe("e2sfca");
    if (query.startsWith("sel")) expect(parsed.sel).toBeNull();
    if (query.startsWith("z")) expect(parsed.view).toBeNull();
  });

  it("accepts every selection kind", () => {
    for (const sel of ["municipio:28079", "seccion:2807901001", "zbs:038", "hospital:hospital:CH0100"]) {
      expect(parseMapUrlState(`sel=${encodeURIComponent(sel)}`).sel).not.toBeNull();
    }
  });
});

describe("table URL state", () => {
  it("parses level, sort column and direction", () => {
    expect(parseTableUrlState("nivel=secciones&orden=e2sfca&dir=desc")).toEqual({
      nivel: "secciones",
      orden: "e2sfca",
      dir: "desc",
    });
  });

  it("falls back to municipalities by name ascending", () => {
    expect(parseTableUrlState("nivel=x&orden=bad%20col&dir=up")).toEqual({ nivel: "municipios", orden: null, dir: "asc" });
    expect(serializeTableUrlState({ nivel: "municipios", orden: null, dir: "asc" })).toBe("");
  });
});
