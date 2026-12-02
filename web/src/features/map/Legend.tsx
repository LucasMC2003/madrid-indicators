"use client";
/** HTML legend (DESIGN §7.4): numeric ranges as text, unit, notes; never drawn in the canvas. */
import type { CSSProperties } from "react";
import mapCopy from "@/copy/es/map.json";
import { fill } from "@/copy/fill";
import { classLabels } from "@/lib/classes";
import { POPULATION_BANDS, TOKENS, sequentialPalette } from "@/lib/tokens";
import type { Layer } from "@/lib/url-state";
import type { IndicatorBreaks } from "./style";

const copy = { map: mapCopy };

const text = copy.map.legend;

export const HATCH_STYLE: CSSProperties = {
  background: `repeating-linear-gradient(135deg, ${TOKENS["ink-500"]} 0 1.5px, ${TOKENS["map-nodata-bg"]} 1.5px 5.66px)`,
};

function Swatch({ style }: { style: CSSProperties }) {
  return <span aria-hidden="true" className="inline-block h-4 w-6 shrink-0 border border-input" style={style} />;
}

function IndicatorLegend({ field, breaks }: { field: "e2sfca" | "two_sfca"; breaks: IndicatorBreaks }) {
  const fieldBreaks = breaks[field];
  const labels = fieldBreaks ? classLabels(fieldBreaks) : [];
  const palette = sequentialPalette(labels.length);
  return (
    <>
      <p className="text-sm font-semibold">{field === "e2sfca" ? text.e2sfca : text.two_sfca}</p>
      <p className="text-sm text-muted-foreground">{field === "e2sfca" ? text.unitE2sfca : text.unitTwoSfca}</p>
      <ul className="mt-2 space-y-1 text-sm" data-testid="legend-classes">
        {labels.map((label, i) => (
          <li key={label} className="flex items-center gap-2">
            <Swatch style={{ background: palette[i] }} />
            <span className="tabular-nums">{label}</span>
            {i === 0 && labels.length > 1 ? <span className="text-muted-foreground">{text.low}</span> : null}
            {i === labels.length - 1 && labels.length > 1 ? <span className="text-muted-foreground">{text.high}</span> : null}
          </li>
        ))}
        <li className="flex items-center gap-2">
          <Swatch style={HATCH_STYLE} />
          <span>{text.noData}</span>
        </li>
      </ul>
      <p className="mt-2 text-xs text-muted-foreground">{fill(text.breaks, { k: labels.length })}</p>
    </>
  );
}

function PopulationLegend() {
  return (
    <>
      <p className="text-sm font-semibold">{text.population}</p>
      <p className="text-sm text-muted-foreground">{text.populationUnit}</p>
      <ul className="mt-2 space-y-1 text-sm">
        {POPULATION_BANDS.map((band) => (
          <li key={band.band} className="flex items-center gap-2">
            <Swatch style={{ background: band.color }} />
            <span className="tabular-nums">{band.label}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-muted-foreground">{text.populationNote}</p>
    </>
  );
}

function HospitalMarker({ size, filled }: { size: number; filled: boolean }) {
  const ink = TOKENS["ink-950"];
  const white = TOKENS.white;
  return (
    <span
      aria-hidden="true"
      className="inline-flex shrink-0 items-center justify-center rounded font-semibold"
      style={{
        width: size,
        height: size,
        fontSize: size * 0.58,
        background: filled ? ink : white,
        color: filled ? white : ink,
        border: `2px solid ${filled ? white : ink}`,
        boxShadow: filled ? `0 0 0 1px ${ink}` : undefined,
      }}
    >
      H
    </span>
  );
}

function HospitalLegend() {
  const items = [
    { size: 24, filled: true, label: text.hospitalSmall },
    { size: 30, filled: true, label: text.hospitalMedium },
    { size: 36, filled: true, label: text.hospitalLarge },
    { size: 24, filled: false, label: text.hospitalNone },
  ];
  return (
    <>
      <p className="mt-3 text-sm font-semibold">{text.hospitals}</p>
      <ul className="mt-1 space-y-1 text-sm">
        {items.map((item) => (
          <li key={item.label} className="flex items-center gap-2">
            <span className="flex w-9 justify-center">
              <HospitalMarker size={item.size} filled={item.filled} />
            </span>
            <span>{item.label}</span>
          </li>
        ))}
      </ul>
    </>
  );
}

export function Legend({ capa, breaks, className }: { capa: Layer; breaks: IndicatorBreaks; className?: string }) {
  return (
    <div className={className} data-testid="map-legend">
      {capa === "poblacion" ? <PopulationLegend /> : <IndicatorLegend field={capa} breaks={breaks} />}
      <HospitalLegend />
    </div>
  );
}
