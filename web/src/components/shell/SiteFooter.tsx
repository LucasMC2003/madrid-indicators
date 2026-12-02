import Link from "next/link";
import commonCopy from "@/copy/es/common.json";
import { getManifest } from "@/lib/data/server";

const copy = { common: commonCopy };

/** Footer: source attributions from the manifest, method note, statement link. FROZEN (stage 3 T3). */
export function SiteFooter() {
  const manifest = getManifest();
  const text = copy.common.footer;
  return (
    <footer className="border-t bg-card" data-testid="site-footer">
      <div className="mx-auto max-w-7xl space-y-2 px-4 py-4 text-sm">
        <p>
          <span className="font-semibold">{text.sources}: </span>
          {manifest.attributions.map((a) => a.text).join(" · ")}
        </p>
        <p className="text-muted-foreground">{text.method}</p>
        <p className="flex flex-wrap gap-4">
          <Link href="/metodologia/" className="text-primary underline underline-offset-2">
            {text.methodologyLink}
          </Link>
          <Link href="/accesibilidad/" className="text-primary underline underline-offset-2">
            {text.statement}
          </Link>
        </p>
      </div>
    </footer>
  );
}
