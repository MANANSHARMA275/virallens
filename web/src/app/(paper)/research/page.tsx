import type { Metadata } from "next";

export const metadata: Metadata = { title: "How I built ViralLens" };

// Stub (D1): the real page comes in a later step of the redesign.
export default function ResearchPage() {
  return (
    <div className="mx-auto max-w-[1280px] px-5 py-16 md:px-8">
      <h1 className="heading text-2xl">How I built ViralLens</h1>
    </div>
  );
}
