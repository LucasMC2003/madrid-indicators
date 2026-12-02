import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { TOKENS } from "./tokens";

const design = readFileSync(path.resolve(__dirname, "../../../DESIGN.md"), "utf8");

describe("map tokens mirror DESIGN.md §2", () => {
  it.each(Object.entries(TOKENS))("%s matches", (name, hex) => {
    const match = new RegExp(`--${name}:\\s*(#[0-9A-Fa-f]{6})`).exec(design);
    expect(match?.[1]?.toUpperCase()).toBe(hex.toUpperCase());
  });
});
