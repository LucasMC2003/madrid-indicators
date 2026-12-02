import type { Metadata, Viewport } from "next";
import { SiteFooter } from "@/components/shell/SiteFooter";
import { SiteHeader } from "@/components/shell/SiteHeader";
import commonCopy from "@/copy/es/common.json";
import { atkinson, atkinsonMono } from "./fonts";
import "./globals.css";

const copy = { common: commonCopy };

export const metadata: Metadata = {
  title: { default: `${copy.common.product.name} · ${copy.common.product.tagline}`, template: `%s · ${copy.common.product.name}` },
  description: copy.common.product.tagline,
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

/** Root shell. FROZEN contract (stage 3 T3). */
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="es" className={`${atkinson.variable} ${atkinsonMono.variable} h-full`}>
      <body className="flex min-h-full flex-col">
        <SiteHeader />
        <main id="contenido" tabIndex={-1} className="flex flex-1 flex-col focus:outline-none">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
