/** Data tables (municipios / secciones / ZBS). OWNED BY T5 — stub from T3. */
import type { Manifest } from "@/types/generated/manifest";

export function DataTableView({ manifest }: { manifest: Manifest }) {
  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-6">
      <h1 className="text-3xl font-semibold">Datos</h1>
      <p className="text-sm text-muted-foreground">{manifest.version}</p>
    </div>
  );
}
