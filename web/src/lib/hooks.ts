"use client";

import { useSyncExternalStore } from "react";

/** Live result of a CSS media query (re-renders when it changes). False during server rendering. */
function useMedia(query: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const m = window.matchMedia(query);
      m.addEventListener("change", onChange);
      return () => m.removeEventListener("change", onChange);
    },
    () => window.matchMedia(query).matches,
    () => false,
  );
}

/** The visitor asked their system for less motion: show the calm version. */
export const useReducedMotion = () => useMedia("(prefers-reduced-motion: reduce)");

/** Phone-sized screen: lighter 3D scenes. */
export const useIsMobile = () => useMedia("(max-width: 768px)");
