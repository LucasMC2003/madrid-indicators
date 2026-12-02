/** Class chip "■ clase 2 de 5" (DESIGN.md §1 signature detail): swatch plus text, never colour alone. */
import factsheetCopy from "@/copy/es/factsheet.json";
import { fill } from "@/copy/fill";
import { classOf, type Breaks } from "@/lib/classes";
import { sequentialPalette } from "@/lib/tokens";

const copy = { factsheet: factsheetCopy };

export function ClassChip({ value, breaks }: { value: number | null | undefined; breaks: Breaks | undefined }) {
  if (!breaks) return null;
  const n = classOf(value, breaks);
  if (n === null) return null;
  const k = breaks.upper.length;
  return (
    <span className="inline-flex items-center gap-1.5 text-sm whitespace-nowrap">
      <span
        aria-hidden="true"
        className="inline-block h-3 w-4 border border-input [print-color-adjust:exact]"
        style={{ backgroundColor: sequentialPalette(k)[n - 1] }}
      />
      {fill(copy.factsheet.chip, { n, k })}
    </span>
  );
}
