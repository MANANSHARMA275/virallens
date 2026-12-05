import Link from "next/link";

// Stub (D1): the hero, timeline and example report come in D3.
export default function HomePage() {
  return (
    <div className="mx-auto max-w-[1280px] px-5 py-16 md:px-8">
      <h1 className="heading max-w-3xl text-3xl">How strong is the opening of your video?</h1>
      <p className="mt-6">
        <Link href="/analyze" className="btn-primary">
          Analyze a video
        </Link>
      </p>
    </div>
  );
}
