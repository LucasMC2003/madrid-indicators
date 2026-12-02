import localFont from "next/font/local";

/**
 * Atkinson Hyperlegible Next and Mono (SIL OFL), self-hosted from @fontsource (DESIGN.md §3).
 * The "latin" subset includes Latin-1 (á, é, ñ, ü, ¿, ¡), enough for Spanish UI text.
 */
export const atkinson = localFont({
  src: [
    { path: "../../node_modules/@fontsource-variable/atkinson-hyperlegible-next/files/atkinson-hyperlegible-next-latin-wght-normal.woff2", style: "normal" },
  ],
  weight: "200 800",
  variable: "--font-atkinson",
  display: "swap",
});

export const atkinsonMono = localFont({
  src: [
    { path: "../../node_modules/@fontsource/atkinson-hyperlegible-mono/files/atkinson-hyperlegible-mono-latin-400-normal.woff2", weight: "400" },
    { path: "../../node_modules/@fontsource/atkinson-hyperlegible-mono/files/atkinson-hyperlegible-mono-latin-600-normal.woff2", weight: "600" },
  ],
  variable: "--font-atkinson-mono",
  display: "swap",
});
