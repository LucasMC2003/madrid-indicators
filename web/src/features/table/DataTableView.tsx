/** Data tables (municipios / secciones / ZBS) at `/datos/` (wireframe docs/design/table-view.md). */
import tableCopy from "@/copy/es/table.json";
import type { Manifest } from "@/types/generated/manifest";
import { DataTableClient } from "./DataTableClient";

const copy = { table: tableCopy };

export function DataTableView({ manifest }: { manifest: Manifest }) {
  const sizes = Object.fromEntries(manifest.files.map((f) => [f.path, f.bytes]));
  return (
    <div className="mx-auto w-full max-w-7xl space-y-4 px-4 py-6">
      <h1 className="text-3xl font-semibold">{copy.table.title}</h1>
      <p className="max-w-prose text-muted-foreground">{copy.table.lead}</p>
      <DataTableClient breaks={manifest.class_breaks} sizes={sizes} />
    </div>
  );
}
