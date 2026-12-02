/** Search over the published search index: Spanish, case- and diacritic-insensitive, ranked. */
import type { SearchEntry } from "@/types/generated/search-index";

export const SEARCH_LIMIT = 8;
const KIND_ORDER: Record<SearchEntry["kind"], number> = { municipio: 0, zbs: 1, hospital: 2, seccion: 3 };

export function normalize(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

/** Lower is better; null when the entry does not match. */
function score(entry: SearchEntry, query: string): number | null {
  const label = normalize(entry.label);
  if (entry.id === query || label === query) return 0;
  if (entry.id.startsWith(query) || label.startsWith(query)) return 1;
  if (label.split(/[\s·,]+/).some((word) => word.startsWith(query))) return 2;
  if (label.includes(query)) return 3;
  return null;
}

export function searchEntries(entries: readonly SearchEntry[], rawQuery: string, limit = SEARCH_LIMIT): SearchEntry[] {
  const query = normalize(rawQuery);
  if (!query) return [];
  return entries
    .map((entry) => ({ entry, rank: score(entry, query) }))
    .filter((r): r is { entry: SearchEntry; rank: number } => r.rank !== null)
    .sort(
      (a, b) =>
        a.rank - b.rank ||
        KIND_ORDER[a.entry.kind] - KIND_ORDER[b.entry.kind] ||
        a.entry.label.localeCompare(b.entry.label, "es") ||
        a.entry.id.localeCompare(b.entry.id),
    )
    .slice(0, limit)
    .map((r) => r.entry);
}
