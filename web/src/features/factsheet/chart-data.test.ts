import { describe, expect, test } from "vitest";
import { classDistribution, comparisonRows, isWithoutAccess, lowestSections, modelRows, niceMax } from "./chart-data";

const section = (id: string, e2sfca: number | null, two_sfca: number | null = e2sfca) => ({
  section_id: id,
  label: `Sección ${id}`,
  population: 1000,
  e2sfca,
  two_sfca,
  rank_region: null,
  rank_municipality: null,
  share_supply_outside_municipality: null,
  zbs_code: null,
  nearest_hospital_id: null,
  nearest_hospital_m: null,
  models: {},
});

describe("modelRows", () => {
  test("lists the six models in a fixed order, base first, null or missing as not computed", () => {
    const rows = modelRows({ kmeans: 3.3, dasymetric_landuse: 3.8, centroid: null }, "dasymetric_landuse");
    expect(rows.map((r) => r.key)).toEqual([
      "dasymetric_landuse",
      "dasymetric_dwellings",
      "kmeans",
      "schac2",
      "centroid",
      "weighted_centroid",
    ]);
    expect(rows[0]).toMatchObject({ value: 3.8, isBase: true });
    expect(rows[0].label).toMatch(/usos del suelo/);
    expect(rows[1].value).toBeNull();
    expect(rows[4].value).toBeNull();
  });
});

describe("comparisonRows", () => {
  test("puts the municipality first (highlighted) then the sections with least access", () => {
    const sheet = {
      cmun: "28007",
      name: "Alcorcón",
      e2sfca: 10.4,
      two_sfca: 11.7,
      sections: [section("a", 5), section("b", 1), section("c", null), section("d", 3)],
    };
    const rows = comparisonRows(sheet, 2);
    expect(rows.map((r) => r.key)).toEqual(["28007", "b", "d"]);
    expect(rows[0]).toMatchObject({ highlight: true, values: [10.4, 11.7] });
    expect(rows[1].values).toEqual([1, 1]);
  });
});

describe("lowestSections", () => {
  test("sorts by E2SFCA ascending, missing values last, without mutating", () => {
    const input = [section("a", 5), section("b", null), section("c", 1)];
    expect(lowestSections(input, 3).map((s) => s.section_id)).toEqual(["c", "a", "b"]);
    expect(input[0].section_id).toBe("a");
  });
});

describe("classDistribution", () => {
  test("counts sections per class and missing values", () => {
    const breaks = { min: 0, upper: [1, 2, 3] };
    const result = classDistribution([section("a", 0.5), section("b", 0.9), section("c", 2.5), section("d", null)], breaks);
    expect(result).toEqual({ counts: [2, 0, 1], missing: 1 });
  });
});

describe("niceMax", () => {
  test("rounds the axis maximum up to a readable step", () => {
    expect(niceMax(10.4)).toBe(12);
    expect(niceMax(0.83)).toBe(1);
    expect(niceMax(0)).toBe(1);
    expect(niceMax(47)).toBe(50);
  });
});

describe("isWithoutAccess", () => {
  test("true when no hospital lies within the catchment", () => {
    expect(isWithoutAccess([{ distance_m: 18901 }], 3600)).toBe(true);
    expect(isWithoutAccess([], 3600)).toBe(true);
    expect(isWithoutAccess([{ distance_m: 1129 }], 3600)).toBe(false);
  });
});
