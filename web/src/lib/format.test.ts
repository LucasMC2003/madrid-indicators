import { describe, expect, it } from "vitest";
import { formatDistance, formatIndicator, formatInteger, formatPercent, formatRank, NO_DATA } from "./format";

describe("es-ES number formatting", () => {
  it("groups thousands always and uses a decimal comma", () => {
    expect(formatInteger(1000)).toBe("1.000");
    expect(formatInteger(2345678)).toBe("2.345.678");
    expect(formatIndicator(2.3456)).toBe("2,35");
    expect(formatIndicator(1234.5)).toBe("1.234,50");
  });

  it("formats distances, shares and ranks", () => {
    expect(formatDistance(950)).toBe("950 m");
    expect(formatDistance(18901)).toBe("18,9 km");
    expect(formatPercent(0.256)).toBe("26 %");
    expect(formatRank(3, 179)).toBe("3.º de 179");
  });

  it("renders missing values as text", () => {
    for (const value of [null, undefined, Number.NaN]) {
      expect(formatIndicator(value)).toBe(NO_DATA);
      expect(formatInteger(value)).toBe(NO_DATA);
    }
  });
});
