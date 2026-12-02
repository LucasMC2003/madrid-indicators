/** Methodology, sources and licences (`/metodologia/`). Values that vary per data version come from the manifest. */
import contentCopy from "@/copy/es/content.json";
import { fill } from "@/copy/fill";
import type { Manifest } from "@/types/generated/manifest";
import { ContentLayout, ContentSection, Paragraphs, SubHeading } from "./ContentLayout";
import { E2sfcaFormulas, TwoSfcaFormulas } from "./methodology/Formulas";
import { DisclosureRules, Downloads, ParametersTables, SourcesTable } from "./methodology/ManifestSections";
import { parameterRows } from "./methodology/manifest-view";

const copy = { content: contentCopy };

const text = copy.content.methodology;
const s = text.sections;

const SECTIONS = [s.measures, s.indicators, s.parameters, s.population, s.limits, s.downloads, s.versions, s.glossary, s.sources] as const;
const toc = SECTIONS.map(({ id, title }) => ({ id, title }));
const entry = (section: (typeof SECTIONS)[number]) => ({ id: section.id, title: section.title });

function demandModelLabel(manifest: Manifest): string | null {
  return parameterRows(manifest.parameters).find((row) => row.key === "demand_model")?.value ?? null;
}

export function MethodologyPage({ manifest }: { manifest: Manifest }) {
  const demandModel = demandModelLabel(manifest);
  return (
    <ContentLayout title={text.title} lead={text.lead} toc={toc}>
      <ContentSection entry={entry(s.measures)}>
        <Paragraphs items={s.measures.paragraphs} />
      </ContentSection>

      <ContentSection entry={entry(s.indicators)}>
        <p>{s.indicators.intro}</p>
        <TwoSfcaFormulas />
        <E2sfcaFormulas />
        <SubHeading>{s.indicators.aggregation.title}</SubHeading>
        <Paragraphs items={s.indicators.aggregation.paragraphs} />
        <p className="rounded-md border bg-card px-3 py-2 font-mono">{s.indicators.publishedValue}</p>
      </ContentSection>

      <ContentSection entry={entry(s.parameters)}>
        <ParametersTables manifest={manifest} />
      </ContentSection>

      <ContentSection entry={entry(s.population)}>
        <Paragraphs items={s.population.paragraphs} />
        {demandModel ? <p>{fill(s.population.modelParameter, { model: demandModel })}</p> : null}
      </ContentSection>

      <ContentSection entry={entry(s.limits)}>
        <div className="space-y-3 rounded-md border border-warning-foreground/30 bg-warning p-4 text-warning-foreground">
          <p>{s.limits.intro}</p>
          <dl className="space-y-3">
            {s.limits.items.map((item) => (
              <div key={item.title}>
                <dt className="font-semibold">{item.title}</dt>
                <dd className="text-pretty">{item.text}</dd>
              </div>
            ))}
          </dl>
        </div>
        <DisclosureRules manifest={manifest} />
      </ContentSection>

      <ContentSection entry={entry(s.downloads)}>
        <Downloads manifest={manifest} />
      </ContentSection>

      <ContentSection entry={entry(s.versions)}>
        <p>{s.versions.intro}</p>
        <ul className="list-disc space-y-2 pl-6">
          {s.versions.items.map((item) => (
            <li key={item} className="text-pretty">
              {item}
            </li>
          ))}
        </ul>
        <p>{s.versions.outro}</p>
      </ContentSection>

      <ContentSection entry={entry(s.glossary)}>
        <dl className="space-y-3">
          {s.glossary.terms.map(({ term, definition }) => (
            <div key={term}>
              <dt className="font-semibold">{term}</dt>
              <dd>{definition}</dd>
            </div>
          ))}
        </dl>
      </ContentSection>

      <ContentSection entry={entry(s.sources)}>
        <SourcesTable manifest={manifest} />
      </ContentSection>
    </ContentLayout>
  );
}
