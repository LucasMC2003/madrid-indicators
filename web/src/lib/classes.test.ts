import { describe, expect, it } from "vitest";
import { classLabels, classOf } from "./classes";

const breaks = { min: 0, upper: [6.022, 10.684, 18.806, 31.743, 52.337] };

describe("indicator classes", () => {
  it("assigns 1-based classes with inclusive upper bounds", () => {
    expect(classOf(0, breaks)).toBe(1);
    expect(classOf(6.022, breaks)).toBe(1);
    expect(classOf(6.03, breaks)).toBe(2);
    expect(classOf(52.337, breaks)).toBe(5);
    expect(classOf(99, breaks)).toBe(5);
    expect(classOf(null, breaks)).toBeNull();
  });

  it("labels ranges as text", () => {
    expect(classLabels(breaks)).toEqual([
      "0,00 – 6,02",
      "6,02 – 10,68",
      "10,68 – 18,81",
      "18,81 – 31,74",
      "31,74 – 52,34",
    ]);
  });
});
