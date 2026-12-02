import Link from "next/link";
import commonCopy from "@/copy/es/common.json";
import { DATA_VERSION } from "@/lib/config";
import { MainNav } from "./MainNav";

const copy = { common: commonCopy };

/** Site header: skip link, product name, main navigation, data-version stamp. FROZEN (stage 3 T3). */
export function SiteHeader() {
  const text = copy.common;
  return (
    <header data-shell className="z-40 border-b bg-card xl:sticky xl:top-0">
      <a
        href="#contenido"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-card focus:px-3 focus:py-2"
      >
        {text.skipLink}
      </a>
      <div className="mx-auto flex min-h-16 max-w-7xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2">
        <Link href="/" className="flex flex-col leading-tight">
          <span className="text-lg font-semibold">{text.product.name}</span>
          <span className="text-sm text-muted-foreground">{text.product.tagline}</span>
        </Link>
        <MainNav />
        <p className="ml-auto text-sm" title={text.version.title}>
          <span className="sr-only">{text.version.title}: </span>
          <span aria-hidden="true">{text.version.label} </span>
          <span className="rounded-full border border-input px-2 py-0.5 font-mono" data-testid="data-version">
            {DATA_VERSION}
          </span>
        </p>
      </div>
    </header>
  );
}
