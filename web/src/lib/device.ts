"use client";

import { useSyncExternalStore } from "react";

/**
 * "Lite mode": show the poster and light CSS animation instead of WebGL (three.js) scenes.
 *
 * Why: on a phone the 3D hero cost ~5.7 s of main-thread blocking in Lighthouse (download, parse and
 * compile of three.js + shaders). The 3D adds atmosphere, not information, so devices that would
 * struggle, or visitors who asked for less, get the light version. Desktop keeps the full 3D.
 *
 * Lite when ANY of these is true:
 * - prefers-reduced-motion          the visitor asked their system for less motion
 * - Save-Data                       the visitor asked their browser to save data
 * - deviceMemory <= 4 GB            weak device (Chrome only; other browsers don't say)
 * - hardwareConcurrency <= 4 cores  weak device
 * - a phone-sized screen or a touch-only pointer
 */
type NavigatorHints = Navigator & {
  deviceMemory?: number;
  connection?: { saveData?: boolean };
};

const QUERIES = ["(prefers-reduced-motion: reduce)", "(max-width: 768px)", "(pointer: coarse)"];

export function isLiteDevice(): boolean {
  // ?3d=1 forces the full 3D (to check it, or to capture the posters); ?3d=0 forces lite mode.
  const force = new URLSearchParams(window.location.search).get("3d");
  if (force === "1" || force === "0") return force === "0";
  const nav = navigator as NavigatorHints;
  if (nav.connection?.saveData) return true;
  if (nav.deviceMemory !== undefined && nav.deviceMemory <= 4) return true;
  if (nav.hardwareConcurrency !== undefined && nav.hardwareConcurrency <= 4) return true;
  return QUERIES.some((q) => window.matchMedia(q).matches);
}

function subscribe(onChange: () => void) {
  const lists = QUERIES.map((q) => window.matchMedia(q));
  lists.forEach((m) => m.addEventListener("change", onChange));
  return () => lists.forEach((m) => m.removeEventListener("change", onChange));
}

/**
 * True on light devices. During server rendering (and the first hydration pass) it is `null`: unknown,
 * so callers render neither the 3D nor the fallback yet, and the poster (always in the HTML) shows.
 */
export function useLiteMode(): boolean | null {
  return useSyncExternalStore(subscribe, isLiteDevice, () => null);
}

/** Touch-first device: native scrolling feels right there, so no smooth-scroll library. */
export function isTouchDevice(): boolean {
  return window.matchMedia("(pointer: coarse)").matches;
}
