import { describe, expect, test } from "vitest";
import {
  COLUMNS,
  filterRows,
  formatBytes,
  formatCell,
  nextSort,
  paginate,
  parseNumber,
  rowLink,
  sortRows,
  statusText,
} from "./table-model";

const breaks = { e2sfca: { min: 0, upper: [1, 2, 3, 4, 5] }, two_sfca: { min: 0, upper: [1, 2, 3, 4, 5] } };

const sections = [
  { section_id: "2800701002", municipality: "Alcorcón", e2sfca: "8.177", population: "1938", rank_region: "36" },
  { section_id: "2803501001", municipality: "Carabaña", e2sfca: "0.0", population: "2166", rank_region: "120" },
  { section_id: "2800701001", municipality: "Alcorcón", e2sfca: "", population: "1233", rank_region: "" },
];

const column = (level: "municipios" | "secciones" | "zbs", key: string) => {
  const found = COLUMNS[level].find((c) => c.key === key);
  if (!found) throw new Error(`no column ${key}`);
  return found;
};

describe("parseNumber", () => {
  test("parses published decimals and treats empty cells as missing", () => {
    expect(parseNumber("8.177")).toBe(8.177);
    expect(parseNumber("0.0")).toBe(0);
    expect(parseNumber("")).toBeNull();
    expect(parseNumber("abc")).toBeNull();
  });
});

describe("sortRows", () => {
  test("sorts numbers ascending with missing values last", () => {
    const sorted = sortRows(sections, column("secciones", "e2sfca"), "asc");
    expect(sorted.map((r) => r.section_id)).toEqual(["2803501001", "2800701002", "2800701001"]);
  });

  test("sorts descending but keeps missing values last", () => {
    const sorted = sortRows(sections, column("secciones", "e2sfca"), "desc");
    expect(sorted.map((r) => r.section_id)).toEqual(["2800701002", "2803501001", "2800701001"]);
  });

  test("sorts text with Spanish collation and does not mutate the input", () => {
    const input = [{ name: "Carabaña" }, { name: "Álamo" }, { name: "Alcorcón" }];
    const sorted = sortRows(input, column("municipios", "name"), "asc");
    expect(sorted.map((r) => r.name)).toEqual(["Álamo", "Alcorcón", "Carabaña"]);
    expect(input[0].name).toBe("Carabaña");
  });

  test("keeps the file order without a sort column", () => {
    expect(sortRows(sections, undefined, "asc")).toEqual(sections);
  });
});

describe("filterRows", () => {
  test("matches names ignoring case and accents", () => {
    expect(filterRows(sections, "carabana", "secciones").map((r) => r.section_id)).toEqual(["2803501001"]);
  });

  test("matches codes by prefix", () => {
    expect(filterRows(sections, "28007", "secciones")).toHaveLength(2);
  });

  test("an empty query keeps every row", () => {
    expect(filterRows(sections, "  ", "secciones")).toHaveLength(3);
  });
});

describe("paginate", () => {
  test("slices pages and clamps out-of-range pages", () => {
    const rows = Array.from({ length: 120 }, (_, i) => ({ i: String(i) }));
    const page = paginate(rows, 2, 50);
    expect(page.rows).toHaveLength(20);
    expect(page).toMatchObject({ page: 2, pageCount: 3, start: 101, end: 120 });
    expect(paginate(rows, 9, 50).page).toBe(2);
    expect(paginate([], 0, 50)).toMatchObject({ page: 0, pageCount: 1, start: 0, end: 0 });
  });
});

describe("formatCell", () => {
  test("formats indicators, integers, percents and missing values in Spanish", () => {
    const row = { e2sfca: "10.427", population_censo_2021: "171576", share_supply_outside_municipality: "0.668" };
    expect(formatCell(row, column("municipios", "e2sfca"), breaks)).toBe("10,43");
    expect(formatCell(row, column("municipios", "population_censo_2021"), breaks)).toBe("171.576");
    expect(formatCell(row, column("municipios", "share_supply_outside_municipality"), breaks)).toBe("67 %");
    expect(formatCell({ e2sfca: "" }, column("municipios", "e2sfca"), breaks)).toBe("Sin datos");
  });

  test("class column shows the class number out of k", () => {
    expect(formatCell({ e2sfca: "2.5" }, column("municipios", "e2sfca_class"), breaks)).toBe("3 de 5");
  });
});

describe("nextSort", () => {
  test("a new column sorts ascending; the same column toggles", () => {
    const base = { nivel: "secciones" as const, orden: null, dir: "asc" as const };
    const first = nextSort(base, "e2sfca");
    expect(first).toEqual({ nivel: "secciones", orden: "e2sfca", dir: "asc" });
    expect(nextSort(first, "e2sfca").dir).toBe("desc");
    expect(nextSort({ ...first, dir: "desc" }, "e2sfca").dir).toBe("asc");
  });
});

describe("rowLink", () => {
  test("municipios link to the fact sheet, other levels to the map selection", () => {
    expect(rowLink("municipios", { cmun: "28007" })).toBe("/municipio/28007/");
    expect(rowLink("secciones", { section_id: "2800701001" })).toBe("/?sel=seccion:2800701001");
    expect(rowLink("zbs", { zbs_code: "069" })).toBe("/?sel=zbs:069");
  });
});

describe("formatBytes", () => {
  test("uses B, kB and MB with Spanish decimals", () => {
    expect(formatBytes(681)).toBe("681 B");
    expect(formatBytes(14133)).toBe("14 kB");
    expect(formatBytes(1_234_567)).toBe("1,2 MB");
  });
});

describe("statusText", () => {
  test("describes count, visible range and sort for the live region", () => {
    const sort = column("secciones", "e2sfca");
    expect(statusText("secciones", { total: 120, start: 51, end: 100 }, sort, "desc")).toBe(
      "120 secciones · mostrando 51–100 · ordenado por Accesibilidad (E2SFCA), de mayor a menor",
    );
    expect(statusText("secciones", { total: 1, start: 1, end: 1 }, undefined, "asc")).toBe("1 sección");
  });
});
