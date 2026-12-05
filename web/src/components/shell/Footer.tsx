import Link from "next/link";

import { LINKS } from "@/lib/links";

/** One quiet line: who built it, links, and the data note. */
export default function Footer() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-[1280px] flex-wrap items-baseline gap-x-6 gap-y-2 px-5 py-6 text-sm text-muted md:px-8">
        <span>Built by Manan Sharma</span>
        <a className="hover:text-fg" href={LINKS.github}>
          GitHub
        </a>
        <Link className="hover:text-fg" href="/model-card">
          Model card
        </Link>
        <Link className="hover:text-fg" href="/research#limits">
          Limits
        </Link>
        <span className="md:ml-auto">
          Research use only. Scores compare your video with Snapchat Spotlight videos from the SnapUGC dataset.
        </span>
      </div>
    </footer>
  );
}
