/** Methodology sections whose content comes from the data version's manifest. */
import contentCopy from "@/copy/es/content.json";
import { fill } from "@/copy/fill";
import { dataUrl } from "@/lib/config";
import type { Manifest } from "@/types/generated/manifest";
import { SubHeading, TableScroll, captionClass, tableClass } from "../ContentLayout";
import { displayUrl, licenceChecks } from "./licence-checks";
import { csvFiles, disclosureRules, formatBytes, formatDataDate, parameterRows, sourceDates } from "./manifest-view";

const copy = { content: contentCopy };

const text = copy.content.methodology.sections;

export function ParametersTables({ manifest }: { manifest: Manifest }) {
  const t = text.parameters;
  const caption = fill(t.caption, { version: manifest.version });
  return (
    <>
      <p>{t.intro}</p>
      <TableScroll label={caption}>
        <table className={tableClass}>
          <caption className={captionClass}>{caption}</caption>
          <thead>
            <tr>
              <th scope="col">{t.columns.name}</th>
              <th scope="col">{t.columns.value}</th>
              <th scope="col">{t.columns.key}</th>
            </tr>
          </thead>
          <tbody>
            {parameterRows(manifest.parameters).map((row) => (
              <tr key={row.key}>
                <th scope="row" className="font-normal">
                  {row.label}
                </th>
                <td className="tabular">{row.value}</td>
                <td className="font-mono">{row.key}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroll>
      <TableScroll label={t.weightsCaption}>
        <table className={tableClass}>
          <caption className={captionClass}>{t.weightsCaption}</caption>
          <thead>
            <tr>
              <th scope="col">{t.weightsColumns.name}</th>
              <th scope="col">{t.weightsColumns.value}</th>
            </tr>
          </thead>
          <tbody>
            {t.weights.map((row) => (
              <tr key={row.name}>
                <th scope="row" className="font-normal">
                  {row.name}
                </th>
                <td className="tabular">{row.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroll>
    </>
  );
}

export function DisclosureRules({ manifest }: { manifest: Manifest }) {
  const t = text.limits;
  return (
    <div data-testid="disclosure-rules" className="space-y-2">
      <SubHeading>{t.disclosureTitle}</SubHeading>
      <p>{t.disclosureIntro}</p>
      <ul className="list-disc space-y-1 pl-6">
        {disclosureRules(manifest.disclosure).map((rule) => (
          <li key={rule}>{rule}</li>
        ))}
      </ul>
      <p>{t.disclosureOutro}</p>
    </div>
  );
}

export function Downloads({ manifest }: { manifest: Manifest }) {
  const t = text.downloads;
  const caption = fill(t.caption, { version: manifest.version });
  return (
    <div data-testid="downloads" className="space-y-4">
      {t.paragraphs.map((p) => (
        <p key={p}>{p}</p>
      ))}
      <p>
        {fill(t.versionLine, {
          version: manifest.version,
          created: formatDataDate(manifest.created.slice(0, 10)),
          engine: manifest.engine_version,
        })}
      </p>
      <p>
        <a href={dataUrl("manifest.json")} className="text-primary hover:text-primary-hover">
          {t.manifestLink}
        </a>
      </p>
      <TableScroll label={caption}>
        <table className={tableClass}>
          <caption className={captionClass}>{caption}</caption>
          <thead>
            <tr>
              <th scope="col">{t.columns.file}</th>
              <th scope="col">{t.columns.size}</th>
              <th scope="col">{t.columns.sha256}</th>
            </tr>
          </thead>
          <tbody>
            {csvFiles(manifest.files).map((file) => (
              <tr key={file.path}>
                <th scope="row" className="font-normal">
                  <a href={dataUrl(file.path)} download className="font-mono text-primary hover:text-primary-hover">
                    {file.path}
                  </a>
                </th>
                <td className="tabular whitespace-nowrap">{formatBytes(file.bytes)}</td>
                <td className="font-mono text-xs break-all">{file.sha256}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroll>
    </div>
  );
}

function TermsCell({ source }: { source: string }) {
  const t = text.sources;
  const checks = licenceChecks(source);
  if (checks.length === 0) return <td className="font-semibold">{t.pending}</td>;
  return (
    <td>
      <ul className="space-y-2">
        {checks.map((check) => (
          <li key={check.url}>
            <a href={check.url} className="break-all text-primary hover:text-primary-hover">
              {displayUrl(check.url)}
            </a>{" "}
            ({fill(t.checkedOn, { date: formatDataDate(check.checked) })}). {check.finding}
            {check.verified ? null : <strong> {t.pending}.</strong>}
          </li>
        ))}
      </ul>
    </td>
  );
}

export function SourcesTable({ manifest }: { manifest: Manifest }) {
  const t = text.sources;
  return (
    <>
      <p>{t.intro}</p>
      <TableScroll label={t.caption}>
        <table className={`${tableClass} min-w-[40rem]`}>
          <caption className={captionClass}>{t.caption}</caption>
          <thead>
            <tr>
              <th scope="col">{t.columns.source}</th>
              <th scope="col">{t.columns.text}</th>
              <th scope="col">{t.columns.date}</th>
              <th scope="col">{t.columns.terms}</th>
            </tr>
          </thead>
          <tbody>
            {manifest.attributions.map((attribution) => {
              const dates = sourceDates(attribution.source, manifest.data_dates);
              return (
                <tr key={attribution.source}>
                  <th scope="row">
                    {attribution.url ? (
                      <a href={attribution.url} className="text-primary hover:text-primary-hover">
                        {attribution.source}
                      </a>
                    ) : (
                      attribution.source
                    )}
                    <span className="mt-1 block font-normal">
                      {t.columns.licence}: <span>{attribution.licence}</span>
                    </span>
                  </th>
                  <td>{attribution.text}</td>
                  <td className="tabular">
                    {dates.length > 0 ? dates.map((d) => <span key={d} className="block whitespace-nowrap">{d}</span>) : t.noDate}
                  </td>
                  <TermsCell source={attribution.source} />
                </tr>
              );
            })}
          </tbody>
        </table>
      </TableScroll>
    </>
  );
}
