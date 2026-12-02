/** Spanish label of a CNH ownership code (`public`/`private`/`mutual`). */
import factsheetCopy from "@/copy/es/factsheet.json";
import { NO_DATA } from "@/lib/format";

const copy = { factsheet: factsheetCopy };

const labels: Record<string, string> = copy.factsheet.hospitals.ownership;

export function ownershipLabel(value: string | null | undefined): string {
  return value ? (labels[value] ?? value) : NO_DATA;
}
