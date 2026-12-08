/**
 * Accessibility statement (`/accesibilidad/`), structured as the model statement of RD 1112/2018
 * (Decisión de Ejecución (UE) 2018/1523). The responsible body and contact are author decisions: they stay as
 * visible ``[PENDIENTE: …]`` placeholders until the author fills them in ``copy/es/content.json``.
 */
import Link from "next/link";
import contentCopy from "@/copy/es/content.json";
import { ContentLayout, ContentSection, SubHeading, WithPlaceholders } from "./ContentLayout";

const copy = { content: contentCopy };

const text = copy.content.accessibility;
const s = text.sections;

const SECTIONS = [s.status, s.nonAccessible, s.preparation, s.contact, s.procedure, s.optional] as const;
const toc = SECTIONS.map(({ id, title }) => ({ id, title }));
const entry = (section: (typeof SECTIONS)[number]) => ({ id: section.id, title: section.title });

function List({ items }: { items: readonly string[] }) {
  return (
    <ul className="list-disc space-y-2 pl-6">
      {items.map((item) => (
        <li key={item} className="text-pretty">
          <WithPlaceholders text={item} />
        </li>
      ))}
    </ul>
  );
}

function NonAccessible() {
  const t = s.nonAccessible;
  const a = t.alternatives;
  return (
    <div data-testid="non-accessible" className="space-y-4">
      <p>{t.intro}</p>
      <SubHeading>{t.lackTitle}</SubHeading>
      <List items={t.items} />
      <SubHeading>{t.alternativesTitle}</SubHeading>
      <p className="text-pretty">
        {a.before}
        <Link href="/datos/" className="text-primary hover:text-primary-hover">
          {a.table}
        </Link>
        {a.middle}
        <Link href="/" className="text-primary hover:text-primary-hover">
          {a.search}
        </Link>
        {a.after}
      </p>
      <SubHeading>{t.burdenTitle}</SubHeading>
      <p>{t.burden}</p>
      <SubHeading>{t.outOfScopeTitle}</SubHeading>
      <p>{t.outOfScope}</p>
    </div>
  );
}

export function AccessibilityStatement() {
  return (
    <ContentLayout
      title={text.title}
      lead={
        <>
          <WithPlaceholders text={text.intro} /> {text.scope}
        </>
      }
      toc={toc}
    >
      <ContentSection entry={entry(s.status)}>
        <p className="text-pretty">{s.status.text}</p>
      </ContentSection>

      <ContentSection entry={entry(s.nonAccessible)}>
        <NonAccessible />
      </ContentSection>

      <ContentSection entry={entry(s.preparation)}>
        <div data-testid="preparation" className="space-y-3">
          <p>{s.preparation.date}</p>
          <p className="text-pretty">{s.preparation.method}</p>
          <p>{s.preparation.review}</p>
        </div>
      </ContentSection>

      <ContentSection entry={entry(s.contact)}>
        <p>{s.contact.intro}</p>
        <List items={s.contact.items} />
        <p>
          {s.contact.channel}{" "}
          <a
            href={`mailto:${s.contact.email}`}
            className="text-primary underline underline-offset-2 [overflow-wrap:anywhere] hover:text-primary-hover"
          >
            {s.contact.email}
          </a>
          .
        </p>
        <p className="text-pretty">{s.contact.requests}</p>
      </ContentSection>

      <ContentSection entry={entry(s.procedure)}>
        <p className="text-pretty">
          <WithPlaceholders text={s.procedure.text} />
        </p>
      </ContentSection>

      <ContentSection entry={entry(s.optional)}>
        <List items={s.optional.items} />
      </ContentSection>
    </ContentLayout>
  );
}
