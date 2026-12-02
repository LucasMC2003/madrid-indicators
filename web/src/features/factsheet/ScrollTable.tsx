/** Table inside its own keyboard-focusable scroll region (DESIGN.md §4: tables scroll, the page does not). */
import type { ReactNode } from "react";

export const th = "px-2 py-2 text-left align-bottom text-sm font-semibold";
export const thNum = "px-2 py-2 text-right align-bottom text-sm font-semibold";
export const td = "px-2 py-2 align-top text-sm";
export const tdNum = "px-2 py-2 text-right align-top text-sm tabular whitespace-nowrap";

export function ScrollTable({ label, caption, children }: { label: string; caption: ReactNode; children: ReactNode }) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className="max-w-full overflow-x-auto rounded-md border bg-card print:overflow-visible print:border-0"
    >
      <table className="w-full border-collapse text-sm [&_tbody_tr]:border-t">
        <caption className="px-2 py-2 text-left text-sm font-semibold">{caption}</caption>
        {children}
      </table>
    </div>
  );
}
