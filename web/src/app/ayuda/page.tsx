import type { Metadata } from "next";
import { HelpPage } from "@/features/content/HelpPage";
import { getManifest } from "@/lib/data/server";

export const metadata: Metadata = { title: "Cómo usar Alcance" };

/** Route `/ayuda/`: step-by-step tutorial for citizens (src/features/content/HelpPage). */
export default function Help() {
  return <HelpPage manifest={getManifest()} />;
}
