import type { Metadata } from "next";
import Link from "next/link";

import { LINKS } from "@/lib/links";
import { site } from "@/lib/site";

export const metadata: Metadata = {
  title: "About",
  description: "Who built ViralLens, why, and with what.",
};

const STACK: [string, string][] = [
  ["Data", "pandas, Spark, dbt and DuckDB; Airflow for the pipeline"],
  ["Models", "LightGBM, CLIP, MiniLM, TF-IDF; MLflow to track runs"],
  ["Serving", "FastAPI, Celery, Redis, Postgres, Docker, Caddy"],
  ["Website", "Next.js, React, Tailwind CSS, React Three Fiber"],
  ["Tools", "Python 3.12 with uv, pytest, ruff, GitHub Actions"],
];

export default function AboutPage() {
  const links = [
    { href: LINKS.github, label: "GitHub", text: "the code, the tests and the project log" },
    { href: LINKS.linkedin, label: "LinkedIn", text: "where to reach me" },
    { href: LINKS.portfolio, label: "Portfolio", text: "my other projects" },
  ].filter((l) => l.href); // an empty link (not filled in yet) is hidden
  return (
    <article className="mx-auto max-w-[1280px] px-5 py-12 md:px-8 md:py-20">
      <div className="max-w-[680px]">
        <h1 className="heading text-2xl md:text-3xl">About</h1>
        <div className="mt-8 space-y-5 font-serif text-lg leading-[1.6]">
          <p>
            I&rsquo;m Manan Sharma. I built ViralLens to learn the whole path of a machine-learning project, from a
            raw research dataset to a model that scores a stranger&rsquo;s upload, and to find out what goes wrong
            between the two.
          </p>
          <p>
            The question is small on purpose: how strong is a short video&rsquo;s opening, compared with{" "}
            {site.dataset.videos_downloaded.toLocaleString("en-US")} Snapchat Spotlight videos? Keeping it small left
            room to do the parts that are easy to skip: checking which download links had died and why, measuring
            every result with an interval, and writing down the limits.
          </p>
          <p>
            It is a research demo. The score is useful for comparing your own videos or two edits of one video, not
            as a promise about reach. The <Link href="/research" className="link">write-up</Link> has the details, and
            the <Link href="/research#limits" className="link">limits</Link> come first if you only read one part.
          </p>
        </div>

        <h2 className="heading mt-14 text-xl">What it&rsquo;s built with</h2>
        <dl className="mt-4 divide-y divide-line border-y border-line">
          {STACK.map(([k, v]) => (
            <div key={k} className="grid gap-1 py-3 sm:grid-cols-[8rem_1fr]">
              <dt className="font-medium">{k}</dt>
              <dd className="text-muted">{v}</dd>
            </div>
          ))}
        </dl>

        <h2 className="heading mt-14 text-xl">Links</h2>
        <ul className="mt-4 space-y-2">
          {links.map((l) => (
            <li key={l.label}>
              <a href={l.href} className="link">
                {l.label}
              </a>
              {l.text && <span className="text-muted"> · {l.text}</span>}
            </li>
          ))}
          <li>
            <Link href="/model-card" className="link">
              Model card
            </Link>
            <span className="text-muted"> · what the model does, its results and limits</span>
          </li>
        </ul>
      </div>
    </article>
  );
}
