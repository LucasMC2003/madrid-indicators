"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import commonCopy from "@/copy/es/common.json";

const copy = { common: commonCopy };

const ITEMS = [
  { href: "/", label: copy.common.nav.map },
  { href: "/datos/", label: copy.common.nav.data },
  { href: "/ayuda/", label: copy.common.nav.help },
  { href: "/metodologia/", label: copy.common.nav.methodology },
  { href: "/accesibilidad/", label: copy.common.nav.accessibility },
] as const;

/** Main navigation with aria-current. FROZEN (stage 3 T3). */
export function MainNav() {
  const pathname = usePathname();
  const current = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));
  return (
    <nav data-shell aria-label={copy.common.nav.label}>
      <ul className="flex flex-wrap gap-1">
        {ITEMS.map((item) => (
          <li key={item.href}>
            <Link
              href={item.href}
              aria-current={current(item.href) ? "page" : undefined}
              className="inline-flex min-h-10 items-center rounded-md px-3 text-base transition-colors hover:bg-muted aria-[current=page]:bg-accent aria-[current=page]:font-semibold aria-[current=page]:shadow-[inset_0_-3px_0_var(--primary)]"
            >
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
