const LINKS = [
  { href: "#how", label: "How" },
  { href: "#data", label: "Data" },
  { href: "#analyze", label: "Analyze" },
  { href: "#compare", label: "Compare" },
  { href: "#results", label: "Results" },
];

/** Fixed top bar. mix-blend-difference keeps it readable over any section. */
export default function Nav() {
  return (
    <>
      <a href="#analyze" className="sr-only-focusable btn btn-accent fixed top-3 left-3 z-[60]">
        Skip to the analyzer
      </a>
      {/* A dark fade behind the bar, so section text scrolling underneath doesn't collide with the links.
          It is a separate layer because the bar itself uses mix-blend-difference, which would invert it. */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-x-0 top-0 z-40 h-20 bg-gradient-to-b from-ink via-ink/85 to-transparent" />
      <header className="fixed inset-x-0 top-0 z-50 mix-blend-difference">
        <div className="mx-auto flex max-w-[1400px] items-center justify-between px-6 py-5 md:px-10">
          <a href="#top" className="font-mono text-sm font-medium tracking-[0.2em] text-paper uppercase">
            ViralLens<span className="text-accent">.</span>
          </a>
          <nav aria-label="Sections" className="hidden gap-8 md:flex">
            {LINKS.map((l) => (
              <a key={l.href} href={l.href} className="label text-paper/80 transition-colors hover:text-paper">
                {l.label}
              </a>
            ))}
          </nav>
          <a href="#analyze" className="label text-paper md:hidden">
            Analyze ↓
          </a>
        </div>
      </header>
    </>
  );
}
