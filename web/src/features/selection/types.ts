/** Side-panel slot contract. FROZEN (stage 3 T3). */
import type { ComponentType } from "react";
import type { SelectionKind } from "@/lib/url-state";

export interface PanelProps {
  /** Id of the selected feature (format per kind in lib/url-state.ts). */
  id: string;
}

export type PanelRegistry = Record<SelectionKind, ComponentType<PanelProps>>;
