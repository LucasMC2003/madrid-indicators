import type { Metadata } from "next";
import { MethodologyPage } from "@/features/content/MethodologyPage";
import { getManifest } from "@/lib/data/server";

export const metadata: Metadata = { title: "Metodología y fuentes" };

/** Route `/metodologia/` (FROZEN, T3): owned by T6 (src/features/content). */
export default function Methodology() {
  return <MethodologyPage manifest={getManifest()} />;
}
