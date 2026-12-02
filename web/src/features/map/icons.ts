/**
 * Raster images registered in the map: hospital markers (DESIGN §7.3) and the no-data hatch. Drawn on a canvas
 * so the map needs no sprite sheet and no glyph server.
 */
import { TOKENS } from "@/lib/tokens";
import type { HospitalIcon } from "./style";
import { NODATA_PATTERN } from "./style";

export const PIXEL_RATIO = 2;

export interface MapImage {
  id: string;
  data: ImageData;
}

/** Marker size in CSS px per icon (24 / 30 / 36 by beds; outline-only when beds are unknown). */
const HOSPITAL_SIZE: Record<HospitalIcon, number> = { "hospital-s": 24, "hospital-m": 30, "hospital-l": 36, "hospital-none": 24 };

function canvas(size: number): CanvasRenderingContext2D | null {
  const element = document.createElement("canvas");
  element.width = size * PIXEL_RATIO;
  element.height = size * PIXEL_RATIO;
  const context = element.getContext("2d");
  context?.scale(PIXEL_RATIO, PIXEL_RATIO);
  return context;
}

function hospital(id: HospitalIcon): MapImage | null {
  const size = HOSPITAL_SIZE[id];
  const ctx = canvas(size);
  if (!ctx) return null;
  const filled = id !== "hospital-none";
  const border = 2;
  ctx.beginPath();
  ctx.roundRect(border / 2, border / 2, size - border, size - border, 4);
  ctx.fillStyle = filled ? TOKENS["ink-950"] : TOKENS.white;
  ctx.fill();
  ctx.lineWidth = border;
  ctx.strokeStyle = filled ? TOKENS.white : TOKENS["ink-950"];
  ctx.stroke();
  ctx.fillStyle = filled ? TOKENS.white : TOKENS["ink-950"];
  ctx.font = `600 ${Math.round(size * 0.58)}px system-ui, sans-serif`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("H", size / 2, size / 2 + 1);
  return { id, data: ctx.getImageData(0, 0, size * PIXEL_RATIO, size * PIXEL_RATIO) };
}

/** 8 × 8 px, 1.5 px diagonal line at 45° in ink-500 on map-nodata-bg. */
function hatch(): MapImage | null {
  const size = 8;
  const ctx = canvas(size);
  if (!ctx) return null;
  ctx.fillStyle = TOKENS["map-nodata-bg"];
  ctx.fillRect(0, 0, size, size);
  ctx.strokeStyle = TOKENS["ink-500"];
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  for (const offset of [-size, 0, size]) {
    ctx.moveTo(offset, size);
    ctx.lineTo(offset + size, 0);
  }
  ctx.stroke();
  return { id: NODATA_PATTERN, data: ctx.getImageData(0, 0, size * PIXEL_RATIO, size * PIXEL_RATIO) };
}

export function mapImages(): MapImage[] {
  const icons: HospitalIcon[] = ["hospital-s", "hospital-m", "hospital-l", "hospital-none"];
  return [...icons.map(hospital), hatch()].filter((image): image is MapImage => image !== null);
}
