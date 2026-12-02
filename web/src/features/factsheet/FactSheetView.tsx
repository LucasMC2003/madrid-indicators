/** Municipality fact sheet. OWNED BY T5 — stub from T3. */
import type { FactSheet } from "@/types/generated/fact-sheet";
import type { Manifest } from "@/types/generated/manifest";

export function FactSheetView({ sheet }: { sheet: FactSheet; manifest: Manifest }) {
  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-6">
      <h1 className="text-3xl font-semibold">{sheet.name}</h1>
    </div>
  );
}
