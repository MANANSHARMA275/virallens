"use client";

import { useEffect } from "react";

import { isTouchDevice } from "@/lib/device";
import { onGsap } from "@/lib/gsap";
import { useReducedMotion } from "@/lib/hooks";

/**
 * Smooth scrolling with Lenis, driven by GSAP's clock so ScrollTrigger animations and the smooth
 * scroll position always agree (no jitter).
 * - Off with reduced motion, and off on touch devices: a phone's own scrolling (momentum, overscroll)
 *   already feels right, and Lenis there only costs main-thread time.
 * - Lenis and GSAP are downloaded after the page is interactive, in their own chunks.
 */
export default function SmoothScroll() {
  const reduced = useReducedMotion();

  useEffect(() => {
    if (reduced || isTouchDevice()) return;
    return onGsap(({ gsap, ScrollTrigger }) => {
      let lenis: import("lenis").default | null = null;
      let tick: ((time: number) => void) | null = null;
      let cancelled = false;
      import("lenis").then(({ default: Lenis }) => {
        if (cancelled) return;
        lenis = new Lenis({ lerp: 0.1, anchors: { offset: -40 }, autoRaf: false });
        lenis.on("scroll", ScrollTrigger.update);
        const l = lenis;
        tick = (time: number) => l.raf(time * 1000);
        gsap.ticker.add(tick);
        gsap.ticker.lagSmoothing(0);
      });
      return () => {
        cancelled = true;
        if (tick) gsap.ticker.remove(tick);
        lenis?.destroy();
      };
    });
  }, [reduced]);

  return null;
}
