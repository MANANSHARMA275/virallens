"use client";

import type { ScrollTrigger as ScrollTriggerType } from "gsap/ScrollTrigger";

/**
 * GSAP + ScrollTrigger, loaded on demand (not in the first JavaScript the page runs).
 *
 * Why: the scroll animations only matter once someone scrolls, but importing GSAP at the top of every
 * section put ~70 KB of it on the critical path. `loadGsap()` downloads it once, in its own chunk,
 * registers ScrollTrigger once, and every caller gets the same copy.
 *
 * Usage inside an effect (the cleanup still runs if the component unmounts before GSAP arrives):
 *     useEffect(() => onGsap(({ gsap, ScrollTrigger }) => {
 *       const ctx = gsap.context(() => { ... }, ref);
 *       return () => ctx.revert();
 *     }), [deps]);
 */
export type Gsap = {
  gsap: typeof import("gsap").gsap;
  ScrollTrigger: typeof ScrollTriggerType;
};

let loading: Promise<Gsap> | null = null;

export function loadGsap(): Promise<Gsap> {
  loading ??= Promise.all([import("gsap"), import("gsap/ScrollTrigger")]).then(([g, st]) => {
    g.gsap.registerPlugin(st.ScrollTrigger);
    return { gsap: g.gsap, ScrollTrigger: st.ScrollTrigger };
  });
  return loading;
}

/** Run `setup` once GSAP has loaded; returns a cleanup for useEffect that also cancels a pending setup. */
export function onGsap(setup: (g: Gsap) => void | (() => void)): () => void {
  let cancelled = false;
  let cleanup: void | (() => void);
  loadGsap().then((g) => {
    if (!cancelled) cleanup = setup(g);
  });
  return () => {
    cancelled = true;
    if (cleanup) cleanup();
  };
}
