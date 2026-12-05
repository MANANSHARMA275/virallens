import type { Metadata, Viewport } from "next";
import { IBM_Plex_Mono, Schibsted_Grotesk, Source_Serif_4 } from "next/font/google";
import "./globals.css";

// Three free fonts (SIL Open Font License), self-hosted by next/font: no request to Google at runtime.
// Schibsted Grotesk: UI and headings. Source Serif 4: the research article. IBM Plex Mono: numbers only.
const sans = Schibsted_Grotesk({ weight: ["400", "500", "700"], subsets: ["latin"], variable: "--nf-sans", display: "swap" });
const serif = Source_Serif_4({
  weight: ["400", "600"],
  style: ["normal", "italic"],
  subsets: ["latin"],
  variable: "--nf-serif",
  display: "swap",
});
const mono = IBM_Plex_Mono({ weight: ["400", "500"], subsets: ["latin"], variable: "--nf-mono", display: "swap" });

export const metadata: Metadata = {
  title: { default: "ViralLens", template: "%s · ViralLens" },
  description:
    "Estimate how the first seconds of a short video rank against 4,500 Snapchat Spotlight videos, and see which moments moved the score. A research demo.",
};

export const viewport: Viewport = { themeColor: "#161719", colorScheme: "dark light" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${serif.variable} ${mono.variable} antialiased`}>
      <body>{children}</body>
    </html>
  );
}
