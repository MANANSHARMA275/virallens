"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";

import LazyCanvas from "@/components/three/LazyCanvas";
import { onGsap } from "@/lib/gsap";
import { useIsMobile, useReducedMotion } from "@/lib/hooks";

// Three.js only runs in the browser and is large: load it after the page, in its own chunk.
const HeroScene = dynamic(() => import("@/components/three/HeroScene"), { ssr: false });

/** Splits a word into letters that animate in one after another (CSS, so it starts at first paint). */
function Letters({ text, offset = 0, accent }: { text: string; offset?: number; accent?: string }) {
  return (
    <span aria-hidden="true" className="inline-block whitespace-nowrap">
      {[...text].map((ch, i) => (
        <span
          key={i}
          className={`hero-char inline-block ${accent?.includes(ch) ? "text-accent" : ""}`}
          style={{ "--i": i + offset } as React.CSSProperties}
        >
          {ch === " " ? " " : ch}
        </span>
      ))}
    </span>
  );
}

export default function Hero() {
  const section = useRef<HTMLElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const progress = useRef(0);
  const reduced = useReducedMotion();
  const mobile = useIsMobile();
  const [halftone, setHalftone] = useState(0);
  const [sceneOn, setSceneOn] = useState(false); // the 3D scene has started: fade the poster out

  useEffect(() => {
    return onGsap(({ gsap, ScrollTrigger }) => {
      const ctx = gsap.context(() => {
        ScrollTrigger.create({
          trigger: section.current,
          start: "top top",
          end: "bottom bottom",
          scrub: true,
          onUpdate: (st) => {
            progress.current = st.progress;
            // Past a third of the way, the phone's screen turns to halftone dots.
            const h = st.progress > 0.32 ? 1 : 0;
            setHalftone((prev) => (prev === h ? prev : h));
            if (reduced || !title.current) return;
            // Kinetic type: the faster you scroll, the more the headline skews and blurs (motion blur).
            const v = gsap.utils.clamp(-1, 1, st.getVelocity() / 3000);
            gsap.to(title.current, { skewY: v * 4, duration: 0.4, ease: "power3.out", overwrite: "auto" });
          },
        });
        if (!reduced) {
          gsap.to(title.current, {
            scrollTrigger: { trigger: section.current, start: "top top", end: "bottom bottom", scrub: true },
            yPercent: -18,
            scale: 1.1,
            filter: "blur(10px)",
            // Not all the way to 0: the headline stays as a dim backdrop until the next section arrives,
            // so the hand-over never shows an empty black screen.
            opacity: 0.25,
            ease: "none",
          });
          gsap.to(".hero-copy", {
            scrollTrigger: { trigger: section.current, start: "top top", end: "40% top", scrub: true },
            y: -60,
            opacity: 0,
            ease: "none",
          });
        }
      }, section);
      return () => ctx.revert();
    });
  }, [reduced]);

  return (
    <section ref={section} className="relative h-[140svh]" aria-labelledby="hero-title">
      <div className="sticky top-0 h-[100svh] min-h-[620px] overflow-hidden">
        <div className="grid-lines pointer-events-none absolute inset-0 opacity-60" />
        {mobile && <div className="halftone pointer-events-none absolute inset-0 opacity-70" />}
        {/* The poster is in the HTML, so it paints first on every device. Desktop: the 3D scene replaces it
            once it has started. Phones and weak devices (lib/device.ts): it stays, with a slow CSS drift. */}
        <picture
          className={`hero-poster pointer-events-none absolute inset-0 transition-opacity duration-700 ${sceneOn ? "opacity-0" : "opacity-100"}`}
        >
          <source media="(max-width: 768px)" srcSet="/media/hero-poster-mobile.webp" />
          <img
            src="/media/hero-poster.webp"
            alt=""
            fetchPriority="high"
            decoding="async"
            className="h-full w-full object-cover"
          />
        </picture>
        <LazyCanvas
          className="absolute inset-0"
          camera={{ position: [0, 0, 6], fov: 35 }}
          onCreated={() => window.setTimeout(() => setSceneOn(true), 400)}
        >
          <HeroScene progress={progress} reduced={reduced} mobile={mobile} halftone={halftone} />
        </LazyCanvas>

        <div className="relative z-10 mx-auto flex h-full max-w-[1400px] flex-col justify-end px-6 pb-14 md:px-10 md:pb-16">
          <h1
            id="hero-title"
            ref={title}
            className="display origin-left text-[clamp(4.6rem,15.5vw,16rem)] will-change-transform [perspective:600px]"
          >
            <span className="sr-only">You have 3 seconds</span>
            <Letters text="You have" />
            <br />
            <Letters text="3 seconds" offset={8} accent="3" />
          </h1>
          <div className="hero-copy mt-8 grid gap-6 md:mt-10 md:grid-cols-12">
            <p className="max-w-xl text-xl leading-snug text-paper/85 md:col-span-6 md:text-2xl">
              Many viewers swipe away in the first seconds. ViralLens predicts how your opening compares with
              real Snapchat Spotlight videos, <em>before</em> you post.
            </p>
            <div className="flex flex-wrap items-end gap-3 md:col-span-6 md:justify-end">
              <a href="#analyze" className="btn btn-accent">
                Score your hook <span aria-hidden="true">↓</span>
              </a>
              <a href="#how" className="btn btn-ghost">
                How it works
              </a>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
