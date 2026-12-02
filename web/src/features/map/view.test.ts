import { describe, expect, it } from "vitest";
import { cameraDuration, pickSelection, queryWith, tooltipFor, type PickedFeature } from "./view";

describe("queryWith (URL view sync)", () => {
  it("changes the layer and keeps the rest of the state", () => {
    expect(queryWith("?sel=municipio:28007", { capa: "poblacion" })).toBe("capa=poblacion&sel=municipio%3A28007");
    expect(queryWith("capa=poblacion&zbs=1", { capa: "e2sfca" })).toBe("zbs=1");
  });

  it("toggles ZBS outlines", () => {
    expect(queryWith("", { zbs: true })).toBe("zbs=1");
    expect(queryWith("zbs=1&capa=two_sfca", { zbs: false })).toBe("capa=two_sfca");
  });

  it("writes the view rounded and drops invalid parameters", () => {
    expect(queryWith("capa=nope", { view: { z: 11.123456, lat: 40.3456789, lon: -3.8312345 } })).toBe(
      "z=11.12&lat=40.34568&lon=-3.83123",
    );
  });
});

describe("pickSelection", () => {
  const section: PickedFeature = { layer: "sections", properties: { section_id: "2800701001", cmun: "28007" } };
  const municipality: PickedFeature = { layer: "municipalities", properties: { cmun: "28007" } };
  const hospital: PickedFeature = { layer: "facilities", properties: { facility_id: "hospital:CH0080" } };

  it("prefers hospitals, then sections from zoom 11, then municipalities", () => {
    expect(pickSelection([section, municipality, hospital], 12)).toEqual({ kind: "hospital", id: "hospital:CH0080" });
    expect(pickSelection([municipality, section], 12)).toEqual({ kind: "seccion", id: "2800701001" });
    expect(pickSelection([section, municipality], 9)).toEqual({ kind: "municipio", id: "28007" });
  });

  it("ignores features with invalid ids and returns null when nothing is left", () => {
    expect(pickSelection([{ layer: "sections", properties: { section_id: "x" } }], 12)).toBeNull();
    expect(pickSelection([], 12)).toBeNull();
  });
});

describe("tooltipFor", () => {
  const breaks = { e2sfca: { min: 0, upper: [6.022, 10.684, 18.806, 31.743, 52.337] } };

  it("gives the section name, Spanish value and class", () => {
    const tip = tooltipFor(
      { layer: "sections", properties: { section_id: "2800701001", municipality: "Alcorcón", e2sfca: 7.036 } },
      "e2sfca",
      breaks,
    );
    expect(tip).toEqual({ title: "Alcorcón · sección 2800701001", value: "7,04", detail: "clase 2 de 5" });
  });

  it("says Sin datos for a section without value", () => {
    const tip = tooltipFor({ layer: "sections", properties: { section_id: "2803501001", municipality: "Carabaña" } }, "e2sfca", breaks);
    expect(tip).toMatchObject({ value: "Sin datos", detail: "" });
  });

  it("gives hospital beds or the no-capacity note", () => {
    expect(tooltipFor({ layer: "facilities", properties: { name: "H. ALCORCÓN", beds: 401 } }, "e2sfca", breaks)).toEqual({
      title: "H. ALCORCÓN",
      value: "401 camas",
      detail: "",
    });
    expect(tooltipFor({ layer: "facilities", properties: { name: "CLÍNICA" } }, "e2sfca", breaks)).toMatchObject({
      value: "Sin camas en el CNH",
    });
  });

  it("gives only the band for grid cells", () => {
    expect(tooltipFor({ layer: "grid_250m", properties: { band: "100-249", population_est: 120 } }, "poblacion", breaks)).toEqual({
      title: "Población estimada (modelo)",
      value: "100 – 249 habitantes (estimado)",
      detail: "",
    });
  });
});

describe("cameraDuration", () => {
  it("is 0 with reduced motion and 600 ms otherwise", () => {
    expect(cameraDuration(true)).toBe(0);
    expect(cameraDuration(false)).toBe(600);
  });
});
