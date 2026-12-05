import type { Metadata } from "next";

export const metadata: Metadata = { title: "About" };

// Stub (D1): the real page comes in a later step of the redesign.
export default function AboutPage() {
  return (
    <div className="mx-auto max-w-[1280px] px-5 py-16 md:px-8">
      <h1 className="heading text-2xl">About</h1>
    </div>
  );
}
