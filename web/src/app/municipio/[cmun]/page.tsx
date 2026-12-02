import type { Metadata } from "next";
import { FactSheetView } from "@/features/factsheet/FactSheetView";
import { getFactSheet, getManifest, listMunicipalities } from "@/lib/data/server";

/** Route `/municipio/<cmun>/` (FROZEN, T3): one pre-rendered fact sheet per municipality of the version. */
export const dynamicParams = false;

export function generateStaticParams() {
  return listMunicipalities().map((cmun) => ({ cmun }));
}

export async function generateMetadata({ params }: PageProps<"/municipio/[cmun]">): Promise<Metadata> {
  const { cmun } = await params;
  return { title: `Ficha de ${getFactSheet(cmun).name}` };
}

export default async function MunicipalityPage({ params }: PageProps<"/municipio/[cmun]">) {
  const { cmun } = await params;
  return <FactSheetView sheet={getFactSheet(cmun)} manifest={getManifest()} />;
}
