"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { LINKS } from "@/lib/links";

const TOOLS = [
  { href: "/analyze", label: "Analyze" },
  { href: "/compare", label: "Compare" },
];
const PAGES = [
  { href: "/research", label: "Research" },
  { href: "/about", label: "About" },
];

function GitHubIcon() {
  return (
    <svg viewBox="0 0 16 16" width="18" height="18" aria-hidden="true" fill="currentColor">
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z" />
    </svg>
  );
}

/** Top bar: wordmark left; on the right the Analyze | Compare switch, then Research, About and GitHub. */
export default function Nav() {
  const path = usePathname();
  // The phone menu remembers the page it was opened on: after a navigation the path differs, so it is closed.
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === path;

  const isActive = (href: string) => path === href || path.startsWith(`${href}/`);

  return (
    <header className="border-b border-line">
      <div className="mx-auto flex h-14 max-w-[1280px] items-center gap-6 px-5 md:px-8">
        <Link href="/" className="text-lg font-bold tracking-[-0.01em] text-fg">
          ViralLens
        </Link>

        <nav aria-label="Main" className="ml-auto hidden items-center gap-6 md:flex">
          {/* A segmented switch between the two tools: one shared border, the active half filled. */}
          <div className="flex rounded-[4px] border border-line p-0.5 text-sm">
            {TOOLS.map((t) => (
              <Link
                key={t.href}
                href={t.href}
                aria-current={isActive(t.href) ? "page" : undefined}
                className={`rounded-[3px] px-3 py-1 transition-colors duration-200 ${
                  isActive(t.href) ? "bg-panel text-fg" : "text-muted hover:text-fg"
                }`}
              >
                {t.label}
              </Link>
            ))}
          </div>
          {PAGES.map((p) => (
            <Link
              key={p.href}
              href={p.href}
              aria-current={isActive(p.href) ? "page" : undefined}
              className={`text-sm transition-colors duration-200 ${isActive(p.href) ? "text-fg" : "text-muted hover:text-fg"}`}
            >
              {p.label}
            </Link>
          ))}
          <a href={LINKS.github} className="text-muted transition-colors duration-200 hover:text-fg" aria-label="ViralLens on GitHub">
            <GitHubIcon />
          </a>
        </nav>

        {/* Phones: wordmark + Analyze + a menu */}
        <div className="ml-auto flex items-center gap-3 md:hidden">
          <Link href="/analyze" className="btn-primary h-9 px-3 text-sm">
            Analyze
          </Link>
          <button
            type="button"
            className="flex h-9 w-9 items-center justify-center rounded-[4px] border border-line text-fg"
            aria-expanded={open}
            aria-controls="phone-menu"
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpenOn(open ? null : path)}
          >
            <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" stroke="currentColor" strokeWidth="1.5">
              {open ? <path d="M3 3l10 10M13 3L3 13" /> : <path d="M2 4h12M2 8h12M2 12h12" />}
            </svg>
          </button>
        </div>
      </div>
      {open && (
        <nav id="phone-menu" aria-label="Main" className="border-t border-line px-5 py-2 md:hidden">
          {[...TOOLS, ...PAGES].map((l) => (
            <Link
              key={l.href}
              href={l.href}
              aria-current={isActive(l.href) ? "page" : undefined}
              className={`block border-b border-line py-3 last:border-0 ${isActive(l.href) ? "text-fg" : "text-muted"}`}
            >
              {l.label}
            </Link>
          ))}
          <a href={LINKS.github} className="block py-3 text-muted">
            GitHub
          </a>
        </nav>
      )}
    </header>
  );
}
