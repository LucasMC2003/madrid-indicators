"use client";
/** Map page. OWNED BY T4 — stub from T3 (renders the frozen selection slot and URL sync). */
import Link from "next/link";
import { SelectionPanel } from "@/features/selection/SelectionPanel";
import { SelectionUrlSync } from "@/features/selection/SelectionUrlSync";

export function MapPage() {
  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-6">
      <h1 className="text-3xl font-semibold">Mapa de accesibilidad hospitalaria</h1>
      <SelectionUrlSync />
      <SelectionPanel className="mt-4" />
      <Link href="/datos/" className="mt-4 inline-block text-primary underline underline-offset-2">
        Ver como tabla
      </Link>
    </div>
  );
}
