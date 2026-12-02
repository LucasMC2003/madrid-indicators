import type { Metadata } from "next";
import { DataTableView } from "@/features/table/DataTableView";
import { getManifest } from "@/lib/data/server";

export const metadata: Metadata = { title: "Datos" };

/** Route `/datos/` (FROZEN, T3): owned by T5 (src/features/table). */
export default function DataPage() {
  return <DataTableView manifest={getManifest()} />;
}
