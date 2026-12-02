/**
 * Horizontal bar chart as an accessible SVG (role="img", labelled by its title and description), always
 * followed by a data table with the same values. No chart library; colours from @/lib/tokens.
 */
import commonCopy from "@/copy/es/common.json";
import { formatIndicator } from "@/lib/format";
import { TOKENS } from "@/lib/tokens";
import { niceMax, type ChartRow } from "./chart-data";
import { ScrollTable, td, tdNum, th, thNum } from "./ScrollTable";

const copy = { common: commonCopy };

export interface ChartSeries {
  key: string;
  label: string;
  color: string;
}

interface BarChartProps {
  id: string;
  title: string;
  description: string;
  series: ChartSeries[];
  rows: ChartRow[];
  /** Header of the first table column (what each row is). */
  rowHeader: string;
  headingLevel?: "h2" | "h3";
}

const WIDTH = 400;
const LABEL_H = 18;
const BAR_H = 12;
const BAR_GAP = 3;
const ROW_GAP = 10;
const LEGEND_H = 22;
const VALUE_W = 56;
const FONT = 12;

function rowHeight(nSeries: number) {
  return LABEL_H + nSeries * BAR_H + (nSeries - 1) * BAR_GAP + ROW_GAP;
}

function Legend({ series }: { series: ChartSeries[] }) {
  const widths = series.map((s) => 24 + s.label.length * 7 + 16);
  const offsets = widths.map((_, i) => widths.slice(0, i).reduce((sum, w) => sum + w, 0));
  return (
    <g>
      {series.map((s, i) => {
        const at = offsets[i];
        return (
          <g key={s.key} transform={`translate(${at},4)`}>
            <rect width={14} height={12} fill={s.color} stroke={TOKENS["ink-500"]} strokeWidth={1} />
            <text x={20} y={10.5} fontSize={FONT} fill={TOKENS["ink-800"]}>
              {s.label}
            </text>
          </g>
        );
      })}
    </g>
  );
}

function Bars({ row, series, max, y }: { row: ChartRow; series: ChartSeries[]; max: number; y: number }) {
  const scale = (WIDTH - VALUE_W) / max;
  return (
    <g transform={`translate(0,${y})`}>
      <text y={13} fontSize={FONT} fontWeight={row.highlight ? 700 : 400} fill={TOKENS["ink-950"]}>
        {row.label}
      </text>
      {row.values.map((value, i) => {
        const top = LABEL_H + i * (BAR_H + BAR_GAP);
        if (value === null) {
          return (
            <text key={series[i].key} y={top + 10} fontSize={FONT} fill={TOKENS["ink-600"]}>
              {copy.common.states.notComputed}
            </text>
          );
        }
        const width = Math.max(value * scale, 0);
        return (
          <g key={series[i].key}>
            <rect
              data-bar
              y={top}
              width={width}
              height={BAR_H}
              fill={series[i].color}
              stroke={row.highlight ? TOKENS["ink-950"] : "none"}
              strokeWidth={row.highlight ? 1.5 : 0}
            />
            <text x={width + 4} y={top + 10} fontSize={FONT} fill={TOKENS["ink-800"]} className="tabular">
              {formatIndicator(value)}
            </text>
          </g>
        );
      })}
    </g>
  );
}

export function BarChart({ id, title, description, series, rows, rowHeader, headingLevel = "h3" }: BarChartProps) {
  const Heading = headingLevel;
  const titleId = `${id}-title`;
  const descId = `${id}-desc`;
  const values = rows.flatMap((r) => r.values).filter((v): v is number => v !== null);
  const max = niceMax(Math.max(0, ...values));
  const legend = series.length > 1 ? LEGEND_H : 0;
  const height = legend + rows.length * rowHeight(series.length);

  return (
    <div className="space-y-3">
      <Heading id={titleId} className="text-lg font-semibold">
        {title}
      </Heading>
      <p id={descId} className="max-w-prose text-sm text-muted-foreground">
        {description}
      </p>
      <svg
        role="img"
        aria-labelledby={`${titleId} ${descId}`}
        viewBox={`0 0 ${WIDTH} ${height}`}
        className="h-auto w-full max-w-xl print:hidden"
        style={{ fontFamily: "var(--font-sans)" }}
      >
        {legend ? <Legend series={series} /> : null}
        {rows.map((row, i) => (
          <Bars key={row.key} row={row} series={series} max={max} y={legend + i * rowHeight(series.length)} />
        ))}
      </svg>
      <ScrollTable label={title} caption={`${title} (datos)`}>
        <thead>
          <tr>
            <th scope="col" className={th}>
              {rowHeader}
            </th>
            {series.map((s) => (
              <th key={s.key} scope="col" className={thNum}>
                {s.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} className={row.highlight ? "bg-accent font-semibold" : undefined}>
              <th scope="row" className={`${td} text-left ${row.highlight ? "font-semibold" : "font-normal"}`}>
                {row.label}
              </th>
              {row.values.map((value, i) => (
                <td key={series[i].key} className={tdNum}>
                  {value === null ? copy.common.states.notComputed : formatIndicator(value)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </ScrollTable>
    </div>
  );
}
