/** Spanish number formatting (DESIGN.md §1). FROZEN contract (stage 3 T3). */

export const NO_DATA = "Sin datos";
const LOCALE = "es-ES";

type Maybe = number | null | undefined;
const missing = (value: Maybe): value is null | undefined => value === null || value === undefined || Number.isNaN(value);

const formatter = (decimals: number) =>
  new Intl.NumberFormat(LOCALE, { useGrouping: "always", minimumFractionDigits: decimals, maximumFractionDigits: decimals });

const integer = formatter(0);
const twoDecimals = formatter(2);
const oneDecimal = formatter(1);

export function formatInteger(value: Maybe): string {
  return missing(value) ? NO_DATA : integer.format(value);
}

/** Indicator values (per 1,000 inhabitants) with two decimals. */
export function formatIndicator(value: Maybe): string {
  return missing(value) ? NO_DATA : twoDecimals.format(value);
}

export function formatDistance(metres: Maybe): string {
  if (missing(metres)) return NO_DATA;
  return metres < 1000 ? `${integer.format(metres)} m` : `${oneDecimal.format(metres / 1000)} km`;
}

/** Share in [0, 1] as a whole percentage with a non-breaking narrow space convention ("26 %"). */
export function formatPercent(share: Maybe): string {
  return missing(share) ? NO_DATA : `${integer.format(share * 100)} %`;
}

export function formatRank(rank: Maybe, total: number): string {
  return missing(rank) ? NO_DATA : `${integer.format(rank)}.º de ${integer.format(total)}`;
}
