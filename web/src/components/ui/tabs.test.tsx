import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./tabs";

/** Bare `data-<name>:` variants compile to `[data-<name>]`; Radix only sets data-state and data-orientation. */
const RADIX_UNSET_VARIANT = /(^|[\s:])(group-)?data-(active|horizontal|vertical)[:/]/;

describe("Tabs", () => {
  it("styles the active trigger through attributes Radix actually sets", () => {
    render(
      <Tabs defaultValue="a">
        <TabsList>
          <TabsTrigger value="a">A</TabsTrigger>
          <TabsTrigger value="b">B</TabsTrigger>
        </TabsList>
        <TabsContent value="a">Panel A</TabsContent>
      </Tabs>,
    );
    const active = screen.getByRole("tab", { name: "A" });
    expect(active).toHaveAttribute("data-state", "active");
    expect(active.className).toContain("data-[state=active]:bg-background");
    for (const element of document.querySelectorAll("[class]")) {
      expect(element.className).not.toMatch(RADIX_UNSET_VARIANT);
    }
  });
});
