import type { Metadata } from "next";

export const metadata: Metadata = { title: "Analyze a video" };

// Stub (D1): the real page comes in a later step of the redesign.
export default function AnalyzePage() {
  return (
    <div className="mx-auto max-w-[1280px] px-5 py-16 md:px-8">
      <h1 className="heading text-2xl">Analyze a video</h1>
    </div>
  );
}
