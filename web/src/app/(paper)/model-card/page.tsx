import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { Metadata } from "next";
import Link from "next/link";

import Markdown from "@/components/paper/Markdown";
import { LINKS } from "@/lib/links";
import { parseMarkdown } from "@/lib/markdown";

export const metadata: Metadata = {
  title: "Model card",
  description: "What the ViralLens model does, how it was trained, its test results and its limits.",
};

/**
 * MODEL_CARD.md, drawn on paper. The page is built once (static), so the file is read at build time:
 * src/data/model-card.md is a copy of the repo's MODEL_CARD.md (the website builds from web/ only; the
 * copy is refreshed by virallens.serving.web_data and checked by tests/test_web_data_copy.py).
 */
export default function ModelCardPage() {
  const src = readFileSync(join(process.cwd(), "src", "data", "model-card.md"), "utf8");
  const blocks = parseMarkdown(src, LINKS.github);
  const title = blocks.find((b) => b.kind === "heading" && b.level === 1);
  return (
    <article className="mx-auto max-w-[1280px] px-5 py-12 font-serif text-lg leading-[1.6] md:px-8 md:py-20">
      <div className="max-w-[680px]">
        <h1 className="heading font-sans text-2xl md:text-3xl">{title?.kind === "heading" ? title.text : "Model card"}</h1>
        <p className="mt-4 font-sans text-muted">
          The model&rsquo;s facts in one place. The story behind them is in{" "}
          <Link href="/research" className="link">
            How I built it
          </Link>
          ; the source file is{" "}
          <a href={`${LINKS.github}/blob/main/MODEL_CARD.md`} className="link">
            MODEL_CARD.md
          </a>
          .
        </p>
        <Markdown blocks={blocks} skipTitle />
      </div>
    </article>
  );
}
