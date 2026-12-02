/** Shared layout for long-form content pages: one h1, in-page table of contents, prose column. */
import type { ReactNode } from "react";
import contentCopy from "@/copy/es/content.json";

const copy = { content: contentCopy };

export interface TocEntry {
  id: string;
  title: string;
}

export function ContentLayout({
  title,
  lead,
  toc,
  children,
}: {
  title: string;
  lead?: ReactNode;
  toc: readonly TocEntry[];
  children: ReactNode;
}) {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 md:py-10">
      <header className="mb-8 max-w-prose">
        <h1 className="text-3xl font-semibold text-balance">{title}</h1>
        {lead ? <p className="mt-3 text-lg text-pretty text-muted-foreground">{lead}</p> : null}
      </header>
      <div className="lg:grid lg:grid-cols-[15rem_minmax(0,1fr)] lg:gap-12">
        <TableOfContents entries={toc} />
        <article className="min-w-0 max-w-prose space-y-10 [&_a]:underline [&_a]:underline-offset-2">{children}</article>
      </div>
    </div>
  );
}

function TableOfContents({ entries }: { entries: readonly TocEntry[] }) {
  return (
    <nav
      aria-label={copy.content.toc}
      className="mb-8 rounded-md border p-4 lg:sticky lg:top-[calc(var(--header-height)+1rem)] lg:mb-0 lg:self-start lg:border-0 lg:p-0"
    >
      <p aria-hidden="true" className="text-sm font-semibold">
        {copy.content.toc}
      </p>
      <ol className="mt-2 space-y-1 text-sm">
        {entries.map((entry) => (
          <li key={entry.id}>
            <a
              href={`#${entry.id}`}
              className="inline-block py-1 text-primary underline underline-offset-2 hover:text-primary-hover"
            >
              {entry.title}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

/** A top-level section: its h2 is the anchor target and receives focus when the TOC link is followed. */
export function ContentSection({ entry, children }: { entry: TocEntry; children: ReactNode }) {
  return (
    <section aria-labelledby={entry.id} className="space-y-4">
      <h2 id={entry.id} tabIndex={-1} className="scroll-mt-4 text-2xl font-semibold text-balance">
        {entry.title}
      </h2>
      {children}
    </section>
  );
}

export function SubHeading({ children }: { children: ReactNode }) {
  return <h3 className="pt-2 text-xl font-semibold text-balance">{children}</h3>;
}

export function Paragraphs({ items }: { items: readonly string[] }) {
  return (
    <>
      {items.map((text) => (
        <p key={text} className="text-pretty">
          {text}
        </p>
      ))}
    </>
  );
}

/** Horizontally scrollable, keyboard-focusable container for a wide table (DESIGN.md §4). */
export function TableScroll({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <div role="region" aria-label={label} tabIndex={0} className="overflow-x-auto rounded-md border focus-visible:outline-2 focus-visible:outline-ring">
        {children}
      </div>
      <p className="text-sm text-muted-foreground md:hidden">{copy.content.scrollHint}</p>
    </div>
  );
}

export const tableClass = "w-full border-collapse text-left text-sm [&_td]:border-t [&_td]:p-2 [&_td]:align-top [&_th]:p-2 [&_th]:align-top [&_th]:font-semibold";
export const captionClass = "p-2 text-left text-sm font-semibold caption-top";

const PENDING = /(\[PENDIENTE: [^\]]+\])/;

/** Highlights author-decision placeholders ``[PENDIENTE: …]`` so they cannot go unnoticed. */
export function WithPlaceholders({ text }: { text: string }) {
  return (
    <>
      {text.split(PENDING).map((part, i) =>
        PENDING.test(part) ? (
          <mark key={i} className="rounded-sm bg-warning px-1 font-semibold text-warning-foreground">
            {part}
          </mark>
        ) : (
          part
        ),
      )}
    </>
  );
}
