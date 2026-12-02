import { describe, expect, it } from "vitest";
import { parseCsv } from "./csv";

describe("parseCsv", () => {
  it("parses headers, quoted commas, escaped quotes and empty cells", () => {
    const text = 'id,name,value\n1,"Hospital, Sur",2.5\n2,"Dice ""hola""",\n';
    expect(parseCsv(text)).toEqual([
      { id: "1", name: "Hospital, Sur", value: "2.5" },
      { id: "2", name: 'Dice "hola"', value: "" },
    ]);
  });

  it("handles CRLF and a missing final newline", () => {
    expect(parseCsv("a,b\r\n1,2")).toEqual([{ a: "1", b: "2" }]);
  });
});
