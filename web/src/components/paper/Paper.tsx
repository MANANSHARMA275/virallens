"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

import { useSeenOnce } from "@/lib/playback";

/**
 * Building blocks for the long-form pages on paper: numbered figures, the contents list, the reading time.
 */

/** A figure that may be wider than the 680 px text column (up to 960 px), with a numbered caption.
 * `children` gets `seen` so the drawing can animate once, the first time it is on screen. */
export function Figure({
  n,
  caption,
  wide = true,
  children,
}: {
  n: number;
  caption: React.ReactNode;
  wide?: boolean;
  children: (seen: boolean) => React.ReactNode;
}) {
  const [ref, seen] = useSeenOnce<HTMLElement>();
  return (
    <figure ref={ref} className={`my-12 font-sans text-base leading-normal ${wide ? "max-w-[960px]" : "max-w-[680px]"}`}>
      {children(seen)}
      <figcaption className="mt-4 max-w-[680px] text-sm text-muted">
        <span className="font-medium text-fg">Figure {n}.</span> {caption}
      </figcaption>
    </figure>
  );
}

export interface Section {
  id: string;
  title: string;
}

/** Contents: a sticky list on the left on wide screens; above the text on phones. Marks the section
 * being read (the last heading that has passed the top third of the screen). */
export function Contents({ sections }: { sections: Section[] }) {
  const [current, setCurrent] = useState<string | null>(null);
  useEffect(() => {
    const els = sections.map((s) => document.getElementById(s.id)).filter((e): e is HTMLElement => e != null);
    // Checked on scroll (at most once per frame). An IntersectionObserver missed jumps, e.g. straight back to
    // the top, where no heading crosses the line and so no callback fires.
    let raf = 0;
    const update = () => {
      raf = 0;
      const passed = els.filter((e) => e.getBoundingClientRect().top < window.innerHeight / 3);
      setCurrent(passed.length ? passed[passed.length - 1].id : null);
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      cancelAnimationFrame(raf);
    };
  }, [sections]);
  return (
    <nav aria-label="Contents" className="text-sm">
      <p className="mb-2 font-medium">Contents</p>
      <ol className="space-y-1.5">
        {sections.map((s) => (
          <li key={s.id}>
            <a
              href={`#${s.id}`}
              aria-current={current === s.id ? "location" : undefined}
              className={`block border-l-2 pl-3 transition-colors duration-200 hover:text-fg ${
                current === s.id ? "border-red-ink text-fg" : "border-transparent text-muted"
              }`}
            >
              {s.title}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

const noSubscribe = () => () => {};

/** "N min read", from the words actually on the page (at about 230 words a minute). The server render
 * has no page to count, so it shows nothing; the browser fills it in (useSyncExternalStore reads the DOM
 * without an extra state update). */
export function ReadingTime({ target }: { target: string }) {
  const minutes = useSyncExternalStore(
    noSubscribe,
    () => {
      const words = document.getElementById(target)?.innerText.split(/\s+/).filter(Boolean).length ?? 0;
      return words ? Math.max(1, Math.round(words / 230)) : null;
    },
    () => null,
  );
  // Reserve the width so the byline doesn't shift when the number appears.
  return (
    <span className="inline-block min-w-[6.5ch]">
      {minutes != null && (
        <>
          <span className="num">{minutes}</span> min read
        </>
      )}
    </span>
  );
}
