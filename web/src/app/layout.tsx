import type { Metadata, Viewport } from "next";
import { Anton, Instrument_Serif, JetBrains_Mono } from "next/font/google";
import "./globals.css";

// Three free fonts (SIL Open Font License), self-hosted by next/font: no request to Google at runtime.
// Anton: giant display headlines. Instrument Serif: editorial text. JetBrains Mono: numbers and data.
const display = Anton({ weight: "400", subsets: ["latin"], variable: "--nf-display", display: "swap" });
const serif = Instrument_Serif({
  weight: "400",
  style: ["normal", "italic"],
  subsets: ["latin"],
  variable: "--nf-serif",
  display: "swap",
});
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--nf-mono", display: "swap" });

export const metadata: Metadata = {
  title: "ViralLens: you have 3 seconds",
  description:
    "Predict the hook of a short video: how it compares with about 4,500 Snapchat Spotlight videos. A research demo.",
};

export const viewport: Viewport = { themeColor: "#0a0a0b", colorScheme: "dark" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${serif.variable} ${mono.variable} antialiased`}>
      <body>{children}</body>
    </html>
  );
}
