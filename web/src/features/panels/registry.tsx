/**
 * Side-panel content per selection kind (contract: src/features/selection/types.ts). Owned by T5.
 * Each panel is a lazy chunk, fetched on the first selection of its kind, so the map page's initial JS carries no
 * panel code (plan stage 3 T7, JS budget).
 */
import dynamic from "next/dynamic";
import type { PanelRegistry } from "@/features/selection/types";
import { PanelLoading } from "./PanelStates";

const loading = () => <PanelLoading />;

export const panels: PanelRegistry = {
  municipio: dynamic(() => import("./MunicipioPanel").then((m) => m.MunicipioPanel), { loading }),
  seccion: dynamic(() => import("./SeccionPanel").then((m) => m.SeccionPanel), { loading }),
  zbs: dynamic(() => import("./ZbsPanel").then((m) => m.ZbsPanel), { loading }),
  hospital: dynamic(() => import("./HospitalPanel").then((m) => m.HospitalPanel), { loading }),
};
