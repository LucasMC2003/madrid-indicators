/**
 * Side-panel content per selection kind. OWNED BY T5 (fact sheets and panels); this stub is replaced there.
 * Contract (frozen in types.ts): one component per SelectionKind receiving PanelProps.
 */
import type { PanelRegistry } from "@/features/selection/types";

function Placeholder({ id }: { id: string }) {
  return <p className="text-sm text-muted-foreground">{id}</p>;
}

export const panels: PanelRegistry = {
  municipio: Placeholder,
  seccion: Placeholder,
  zbs: Placeholder,
  hospital: Placeholder,
};
