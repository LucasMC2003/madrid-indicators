/**
 * Help page (`/ayuda/`): a step-by-step tutorial for citizens comparing areas by hospital access.
 * Text lives in ``copy/es/content.json`` (``help``); screenshots in ``public/ayuda/``, captured with
 * ``scripts/help-screenshots.mjs`` against a build with the real data.
 */
import Image from "next/image";
import Link from "next/link";
import contentCopy from "@/copy/es/content.json";
import { fill } from "@/copy/fill";
import { formatDistance } from "@/lib/format";
import type { Manifest } from "@/types/generated/manifest";
import { ContentLayout, ContentSection, Paragraphs, SubHeading } from "./ContentLayout";

const text = contentCopy.help;
const s = text.sections;

const SECTIONS = [s.about, s.search, s.map, s.panel, s.table, s.factsheet, s.example, s.caveats] as const;
const toc = SECTIONS.map(({ id, title }) => ({ id, title }));
const entry = (section: (typeof SECTIONS)[number]) => ({ id: section.id, title: section.title });

interface Figure {
  src: string;
  width: number;
  height: number;
  alt: string;
  caption: string;
}

interface Term {
  term: string;
  definition: string;
}

function Steps({ items }: { items: readonly string[] }) {
  return (
    <ol className="list-decimal space-y-2 pl-6">
      {items.map((item) => (
        <li key={item} className="text-pretty">
          {item}
        </li>
      ))}
    </ol>
  );
}

function Bullets({ items }: { items: readonly string[] }) {
  return (
    <ul className="list-disc space-y-2 pl-6">
      {items.map((item) => (
        <li key={item} className="text-pretty">
          {item}
        </li>
      ))}
    </ul>
  );
}

function Terms({ items }: { items: readonly Term[] }) {
  return (
    <dl className="space-y-2">
      {items.map(({ term, definition }) => (
        <div key={term}>
          <dt className="inline font-semibold">{term}: </dt>
          <dd className="inline text-pretty">{definition}</dd>
        </div>
      ))}
    </dl>
  );
}

function Screenshot({ figure }: { figure: Figure }) {
  return (
    <figure className="space-y-2">
      <Image
        src={figure.src}
        width={figure.width}
        height={figure.height}
        alt={figure.alt}
        sizes="(min-width: 1024px) 65ch, 100vw"
        className="h-auto w-full rounded-md border"
      />
      <figcaption className="text-sm text-muted-foreground">{figure.caption}</figcaption>
    </figure>
  );
}

function Tip({ children }: { children: string }) {
  return <p className="rounded-md border-l-4 border-primary bg-muted p-3 text-pretty">{children}</p>;
}

export function HelpPage({ manifest }: { manifest: Manifest }) {
  const d0 = manifest.parameters.d0_m;
  const radius = formatDistance(typeof d0 === "number" ? d0 : null);
  return (
    <ContentLayout title={text.title} lead={text.lead} toc={toc}>
      <ContentSection entry={entry(s.about)}>
        <Paragraphs items={s.about.paragraphs} />
        <SubHeading>{s.about.limitsTitle}</SubHeading>
        <Bullets items={s.about.limits.map((item) => fill(item, { d0: radius }))} />
        <p className="text-sm text-muted-foreground">{text.capturesNote}</p>
      </ContentSection>

      <ContentSection entry={entry(s.search)}>
        <p>{s.search.intro}</p>
        <Steps items={s.search.steps} />
        <Screenshot figure={s.search.figure} />
        <Tip>{s.search.tip}</Tip>
        <SubHeading>{s.search.glossaryTitle}</SubHeading>
        <Terms items={s.search.glossary} />
      </ContentSection>

      <ContentSection entry={entry(s.map)}>
        <p className="text-pretty">{s.map.intro}</p>
        <Bullets items={s.map.steps} />
        <p className="text-pretty">{s.map.classes}</p>
        <Screenshot figure={s.map.figure} />
        <SubHeading>{s.map.layersTitle}</SubHeading>
        <p>{s.map.layersIntro}</p>
        <Terms items={s.map.layers} />
        <p className="text-pretty">{s.map.zoom}</p>
      </ContentSection>

      <ContentSection entry={entry(s.panel)}>
        <p className="text-pretty">{s.panel.intro}</p>
        <Terms items={s.panel.fields} />
        {s.panel.figures.map((figure) => (
          <Screenshot key={figure.src} figure={figure} />
        ))}
        <Tip>{s.panel.share}</Tip>
      </ContentSection>

      <ContentSection entry={entry(s.table)}>
        <p className="text-pretty">{s.table.intro}</p>
        <Steps items={s.table.steps} />
        <Screenshot figure={s.table.figure} />
        <p className="text-pretty">{s.table.csv}</p>
      </ContentSection>

      <ContentSection entry={entry(s.factsheet)}>
        <p className="text-pretty">{s.factsheet.intro}</p>
        <Bullets items={s.factsheet.items} />
        {s.factsheet.figures.map((figure) => (
          <Screenshot key={figure.src} figure={figure} />
        ))}
        <p className="text-pretty">{s.factsheet.print}</p>
      </ContentSection>

      <ContentSection entry={entry(s.example)}>
        <p className="text-pretty">{s.example.intro}</p>
        <Steps items={s.example.steps} />
        <p className="text-pretty">{s.example.reading}</p>
        <Tip>{s.example.conclusion}</Tip>
      </ContentSection>

      <ContentSection entry={entry(s.caveats)}>
        <p>{s.caveats.intro}</p>
        <Bullets items={s.caveats.items} />
        <p className="text-pretty">
          {s.caveats.closingBefore}
          <Link href="/metodologia/" className="text-primary hover:text-primary-hover">
            {s.caveats.closingLink}
          </Link>
          {s.caveats.closingAfter}
        </p>
      </ContentSection>
    </ContentLayout>
  );
}
