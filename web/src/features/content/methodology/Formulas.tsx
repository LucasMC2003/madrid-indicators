/**
 * Indicator formulas as accessible HTML text (no images, no MathML): ``<var>`` for symbols, ``<sub>`` for
 * indices. Each formula is followed by a plain-language explanation in the page (thesis §2.1.3, §4.4;
 * ``engine.indicators.two_step_fca``).
 */
import type { ReactNode } from "react";
import contentCopy from "@/copy/es/content.json";
import { SubHeading } from "../ContentLayout";

const copy = { content: contentCopy };

const text = copy.content.methodology.sections.indicators;

function Formula({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <figure className="space-y-1">
      <figcaption className="text-sm text-muted-foreground">{label}</figcaption>
      <p data-testid={`formula-${id}`} className="overflow-x-auto rounded-md border bg-card px-3 py-2 font-mono text-base">
        {children}
      </p>
    </figure>
  );
}

const V = ({ children }: { children: ReactNode }) => <var className="italic">{children}</var>;

/** Σ with its range written as a subscript, e.g. Σ_{k : d_kj ≤ d₀}. */
const Sum = ({ over }: { over: ReactNode }) => (
  <>
    Σ<sub>{over}</sub>{" "}
  </>
);

function Symbols({ items }: { items: readonly string[] }) {
  return (
    <div>
      <p className="font-semibold">{text.symbolsTitle}</p>
      <ul className="mt-1 list-disc space-y-1 pl-6">
        {items.map((item) => {
          const [symbol, ...rest] = item.split(": ");
          return (
            <li key={item}>
              <span className="font-mono">{symbol}</span>: {rest.join(": ")}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function InWords({ children }: { children: string }) {
  return (
    <p className="text-pretty">
      <strong>{text.inWords}</strong> {children}
    </p>
  );
}

/** Range "variable : d_pair ≤ d₀" of a sum over the catchment. */
const withinCatchment = (variable: string, pair: string) => (
  <>
    <V>{variable}</V> : <V>d</V>
    <sub>{pair}</sub> ≤ <V>d</V>₀
  </>
);

export function TwoSfcaFormulas() {
  const t = text.twoSfca;
  return (
    <>
      <SubHeading>{t.title}</SubHeading>
      <Formula id="2sfca-ratio" label={t.step1}>
        <V>R</V>
        <sub>j</sub> = <V>S</V>
        <sub>j</sub> / <Sum over={withinCatchment("k", "kj")} />
        <V>P</V>
        <sub>k</sub>
      </Formula>
      <Formula id="2sfca-access" label={t.step2}>
        <V>A</V>
        <sub>i</sub> = <Sum over={withinCatchment("j", "ij")} />
        <V>R</V>
        <sub>j</sub>
      </Formula>
      <InWords>{t.words}</InWords>
      <Symbols items={t.symbols} />
    </>
  );
}

export function E2sfcaFormulas() {
  const t = text.e2sfca;
  return (
    <>
      <SubHeading>{t.title}</SubHeading>
      <Formula id="decay" label={t.decay}>
        <V>W</V>(<V>d</V>) = exp(−<V>d</V>² / (2<V>β</V>²))
      </Formula>
      <Formula id="capacity" label={t.capacity}>
        <V>S*</V>
        <sub>j</sub> = <V>f</V>
        <sub>j</sub> · (camas<sub>j</sub> + 0,3 · <V>b</V>
        <sub>j</sub>)
      </Formula>
      <Formula id="e2sfca-ratio" label={t.step1}>
        <V>R*</V>
        <sub>j</sub> = <V>S*</V>
        <sub>j</sub> / <Sum over={withinCatchment("k", "kj")} />
        <V>P</V>
        <sub>k</sub> · <V>W</V>(<V>d</V>
        <sub>kj</sub>)
      </Formula>
      <Formula id="e2sfca-access" label={t.step2}>
        <V>A*</V>
        <sub>i</sub> ={" "}
        <Sum
          over={
            <>
              <V>j</V> ∈ <V>K</V>(<V>i</V>), <V>d</V>
              <sub>ij</sub> ≤ <V>d</V>₀
            </>
          }
        />
        <V>R*</V>
        <sub>j</sub> · <V>W</V>(<V>d</V>
        <sub>ij</sub>)
      </Formula>
      <InWords>{t.words}</InWords>
      <Symbols items={t.symbols} />
    </>
  );
}
