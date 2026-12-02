/** Methodology, sources and licences. OWNED BY T6 — stub from T3. */
import type { Manifest } from "@/types/generated/manifest";

export function MethodologyPage({ manifest }: { manifest: Manifest }) {
  return (
    <div className="mx-auto max-w-prose px-4 py-6">
      <h1 className="text-3xl font-semibold">Metodología y fuentes</h1>
      <p>{manifest.method_note}</p>
    </div>
  );
}
