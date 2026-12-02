import type { Metadata } from "next";
import { AccessibilityStatement } from "@/features/content/AccessibilityStatement";

export const metadata: Metadata = { title: "Declaración de accesibilidad" };

/** Route `/accesibilidad/` (FROZEN, T3): owned by T6 (src/features/content). */
export default function Accessibility() {
  return <AccessibilityStatement />;
}
