"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef } from "react";

import LazyCanvas from "@/components/three/LazyCanvas";
import { onGsap } from "@/lib/gsap";
import { useIsMobile, useReducedMotion } from "@/lib/hooks";

const ArcScene = dynamic(() => import("@/components/three/ArcScene"), { ssr: false });

const WORDS = "Most viewers decide in the first seconds.".split(" ");

export default function Problem() {
  const section = useRef<HTMLElement>(null);
  const progress = useRef(0);
  const reduced = useReducedMotion();
  const mobile = useIsMobile();

  useEffect(() => {
    return onGsap(({ gsap, ScrollTrigger }) => {
      const ctx = gsap.context(() => {
        ScrollTrigger.create({
          trigger: section.current,
          start: "top top",
          end: "bottom bottom",
          scrub: true,
          onUpdate: (st) => (progress.current = st.progress),
        });
        if (reduced) return;
        // Each word brightens in turn as you scroll: reading speed is tied to scroll speed.
        gsap.fromTo(
          ".problem-word",
          { opacity: 0.12, y: 30 },
          {
            opacity: 1,
            y: 0,
            stagger: 0.12,
            ease: "power2.out",
            scrollTrigger: { trigger: section.current, start: "top 60%", end: "45% bottom", scrub: true },
          },
        );
        gsap.fromTo(
          ".problem-note",
          { opacity: 0 },
          { opacity: 1, scrollTrigger: { trigger: section.current, start: "40% bottom", end: "60% bottom", scrub: true } },
        );
      }, section);
      return () => ctx.revert();
    });
  }, [reduced]);

  return (
    <section ref={section} id="problem" className="relative h-[230svh]" aria-labelledby="problem-title">
      <div className="sticky top-0 h-[100svh] overflow-hidden">
        <LazyCanvas
          className="absolute inset-0"
          camera={{ position: [0, 0.2, 7.5], fov: 45 }}
          fallback={<div className="halftone absolute inset-0 opacity-40" />}
        >
          <ArcScene progress={progress} count={mobile ? 22 : 56} reduced={reduced} />
        </LazyCanvas>
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_center,rgba(10,10,11,0.92)_20%,rgba(10,10,11,0)_70%)]" />
        <div className="relative z-10 mx-auto flex h-full max-w-[1200px] flex-col items-center justify-center px-6 text-center">
          <p className="label mb-8">
            <span className="text-accent">01</span> / The problem
          </p>
          <h2 id="problem-title" className="display text-[clamp(3.2rem,9vw,9.5rem)]">
            {WORDS.map((w, i) => (
              <span key={i} className={`problem-word inline-block ${w === "first" ? "text-accent" : ""}`}>
                {w}&nbsp;
              </span>
            ))}
          </h2>
          <p className="problem-note mt-10 max-w-xl text-xl text-paper/80">
            The hook score is the share of viewers who keep watching past the opening. On short video, that is
            where most attention is won or lost.
          </p>
        </div>
      </div>
    </section>
  );
}
