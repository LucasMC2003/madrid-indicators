/** Side-panel content per selection kind (contract: src/features/selection/types.ts). Owned by T5. */
import type { PanelRegistry } from "@/features/selection/types";
import { HospitalPanel } from "./HospitalPanel";
import { MunicipioPanel } from "./MunicipioPanel";
import { SeccionPanel } from "./SeccionPanel";
import { ZbsPanel } from "./ZbsPanel";

export const panels: PanelRegistry = {
  municipio: MunicipioPanel,
  seccion: SeccionPanel,
  zbs: ZbsPanel,
  hospital: HospitalPanel,
};
