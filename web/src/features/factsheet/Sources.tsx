/** "Fuentes y versión": data version, reference dates, attributions and CSV downloads. */
import factsheetCopy from "@/copy/es/factsheet.json";
import { fill } from "@/copy/fill";
import { dataUrl } from "@/lib/config";
import type { TableName } from "@/lib/data/client";
import type { Manifest } from "@/types/generated/manifest";

const copy = { factsheet: factsheetCopy };

const text = copy.factsheet.sources;
const dateNames: Record<string, string> = text.dateNames;
const DOWNLOADS: TableName[] = ["sections", "municipalities", "zbs", "facilities"];
const fileNames: Record<string, string> = text.files;
const link = "text-primary underline underline-offset-2 hover:text-primary-hover";

/** "2021-01-01" → "01-01-2021"; other strings unchanged. */
export function formatDate(iso: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  return match ? `${match[3]}-${match[2]}-${match[1]}` : iso;
}

export function Sources({ manifest }: { manifest: Manifest }) {
  return (
    <section aria-labelledby="sources-heading" data-testid="data-sources" className="space-y-4 text-sm">
      <h2 id="sources-heading" className="text-2xl font-semibold">
        {text.heading}
      </h2>
      <dl className="grid gap-x-4 gap-y-1 sm:grid-cols-[max-content_1fr]">
        <dt className="font-semibold">{text.version}</dt>
        <dd className="font-mono break-all">{manifest.version}</dd>
        <dt className="font-semibold">{text.created}</dt>
        <dd>{formatDate(manifest.created)}</dd>
        <dt className="font-semibold">{text.dates}</dt>
        <dd>
          {Object.entries(manifest.data_dates)
            .map(([key, value]) => `${dateNames[key] ?? key} ${formatDate(value)}`)
            .join(" · ")}
        </dd>
      </dl>
      <h3 className="text-lg font-semibold">{text.attributions}</h3>
      <ul className="list-disc space-y-1 pl-5">
        {manifest.attributions.map((a) => (
          <li key={a.source}>
            {a.text} <span className="text-muted-foreground">({a.licence})</span>
          </li>
        ))}
      </ul>
      <div data-no-print className="space-y-2">
        <h3 className="text-lg font-semibold">{text.downloads}</h3>
        <ul className="flex flex-wrap gap-x-6 gap-y-2">
          {DOWNLOADS.map((name) => (
            <li key={name}>
              <a href={dataUrl(`tables/${name}.csv`)} download className={link}>
                {fill(text.csv, { name: fileNames[name] })}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
