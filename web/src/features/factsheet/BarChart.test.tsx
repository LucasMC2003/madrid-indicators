import { render, screen, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { BarChart } from "./BarChart";

const series = [
  { key: "e2sfca", label: "E2SFCA", color: "#00224E" },
  { key: "two_sfca", label: "2SFCA", color: "#7D7C78" },
];

describe("BarChart", () => {
  test("is an accessible image followed by a data table with the same values", () => {
    render(
      <BarChart
        id="cmp"
        title="2SFCA frente a E2SFCA"
        description="Camas por 1.000 habitantes"
        series={series}
        rowHeader="Zona"
        rows={[
          { key: "28007", label: "Alcorcón", values: [10.427, 11.682], highlight: true },
          { key: "s1", label: "Sección 1", values: [0, null] },
        ]}
      />,
    );
    const img = screen.getByRole("img", { name: /2SFCA frente a E2SFCA/ });
    expect(img.tagName.toLowerCase()).toBe("svg");
    expect(img).toHaveAccessibleName(/Camas por 1\.000 habitantes/);

    const table = screen.getByRole("table", { name: /2SFCA frente a E2SFCA/ });
    expect(img.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(table).getAllByRole("columnheader").map((th) => th.textContent)).toEqual(["Zona", "E2SFCA", "2SFCA"]);
    const alcorcon = within(table).getByRole("row", { name: /Alcorcón/ });
    expect(alcorcon).toHaveTextContent("10,43");
    expect(alcorcon).toHaveTextContent("11,68");
    expect(within(table).getByRole("row", { name: /Sección 1/ })).toHaveTextContent("No calculado");
    expect(within(table).getByRole("rowheader", { name: "Alcorcón" })).toHaveAttribute("scope", "row");
  });

  test("draws one bar per non-null value with a width proportional to the value", () => {
    const { container } = render(
      <BarChart
        id="m"
        title="Modelos"
        description="d"
        series={[series[0]]}
        rowHeader="Modelo"
        rows={[
          { key: "a", label: "A", values: [4] },
          { key: "b", label: "B", values: [2] },
          { key: "c", label: "C", values: [null] },
        ]}
      />,
    );
    const bars = container.querySelectorAll("rect[data-bar]");
    expect(bars).toHaveLength(2);
    const [a, b] = Array.from(bars).map((r) => Number(r.getAttribute("width")));
    expect(a).toBeCloseTo(b * 2, 5);
    expect(container.querySelector("svg")).toHaveTextContent("No calculado");
  });
});
