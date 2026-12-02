import type { Metadata } from "next";
import { MapPage } from "@/features/map/MapPage";

export const metadata: Metadata = { title: "Mapa" };

/** Route `/` (FROZEN, T3): the map feature is owned by T4 (src/features/map). */
export default function Home() {
  return <MapPage />;
}
