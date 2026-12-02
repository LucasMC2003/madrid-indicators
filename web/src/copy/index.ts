/**
 * Spanish UI copy. common.json is FROZEN (T3); each feature owns its own file (map, factsheet, table, content).
 * Client modules import only the JSON namespaces they read (`@/copy/es/<ns>.json`) and `fill` from `@/copy/fill`:
 * the bundler keeps this aggregate whole, so importing it from a client module ships every text (JS budget, T7).
 */
import common from "./es/common.json";
import content from "./es/content.json";
import factsheet from "./es/factsheet.json";
import map from "./es/map.json";
import table from "./es/table.json";

export { fill } from "./fill";
export const copy = { common, map, factsheet, table, content };
