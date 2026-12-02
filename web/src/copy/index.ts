/** Spanish UI copy. common.json is FROZEN (T3); each feature owns its own file (map, factsheet, table, content). */
import common from "./es/common.json";
import content from "./es/content.json";
import factsheet from "./es/factsheet.json";
import map from "./es/map.json";
import table from "./es/table.json";

export const copy = { common, map, factsheet, table, content };

/** Replace ``{name}`` placeholders. */
export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? `{${key}}`));
}
