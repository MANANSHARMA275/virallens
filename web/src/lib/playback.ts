"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { useReducedMotion } from "./hooks";
import { WINDOW } from "./moments";

/** Moving a video element's time (a DOM write, outside React state; kept in one helper). */
function setVideoTime(v: HTMLVideoElement, t: number) {
  v.currentTime = t;
}

/**
 * The playhead clock for one <video>: `time` follows the video while it plays (every animation frame),
 * and `seek` moves the video. Playback covers the first 5 seconds and stops there (or loops, for the
 * home page clip).
 */
export function useVideoClock(video: React.RefObject<HTMLVideoElement | null>, { loop = false } = {}) {
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const tick = () => {
      const v = video.current;
      if (!v) return;
      if (v.currentTime >= WINDOW || v.ended) {
        if (loop) {
          setVideoTime(v, 0);
          void v.play();
        } else {
          v.pause();
          setPlaying(false);
          setTime(Math.min(WINDOW, v.currentTime));
          return;
        }
      }
      setTime(Math.min(WINDOW, v.currentTime));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, loop, video]);

  const seek = useCallback(
    (t: number) => {
      const v = video.current;
      if (v) setVideoTime(v, Math.min(t, Math.max(0, (v.duration || WINDOW) - 0.05)));
      setTime(t);
    },
    [video],
  );
  const play = useCallback(() => {
    const v = video.current;
    if (!v) return;
    if (v.currentTime >= Math.min(WINDOW, v.duration || WINDOW) - 0.1) setVideoTime(v, 0);
    void v.play().then(() => setPlaying(true), () => setPlaying(false));
  }, [video]);
  const pause = useCallback(() => {
    video.current?.pause();
    setPlaying(false);
  }, [video]);

  return { time, playing, seek, play, pause, setPlaying };
}

/**
 * A one-time sweep from 0 to 5 s when `key` changes (a new report): the timeline's markers pop in as the
 * sweep passes their timestamps, which shows WHEN each moment happens. Calm version: everything at once.
 */
export function useSweep(key: unknown, durationMs = 1600): number {
  const reduced = useReducedMotion();
  const [reveal, setReveal] = useState(WINDOW);
  useEffect(() => {
    if (key == null || reduced) return;
    let raf = 0;
    const t0 = performance.now();
    const tick = (now: number) => {
      const p = Math.min(1, (now - t0) / durationMs);
      setReveal(p * WINDOW);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [key, reduced, durationMs]);
  return reduced ? WINDOW : reveal;
}

/** Counts up to `value` once (ease-out), the first time `run` is true. */
export function useCountUp(value: number, run: boolean, durationMs = 900): number {
  const reduced = useReducedMotion();
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (!run || reduced) return;
    let raf = 0;
    const t0 = performance.now();
    const tick = (now: number) => {
      const p = Math.min(1, (now - t0) / durationMs);
      setShown(Math.round(value * (1 - (1 - p) ** 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value, run, reduced, durationMs]);
  return reduced || !run ? value : shown;
}

/** True once the element has been on screen (then stays true): for "grow once when seen" animations. */
export function useSeenOnce<T extends Element>(): [React.RefObject<T | null>, boolean] {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || seen) return;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          setSeen(true);
          io.disconnect();
        }
      },
      // any part on screen, 10% above the bottom edge (a fraction threshold fails for elements taller than the screen)
      { threshold: 0, rootMargin: "0px 0px -10% 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [seen]);
  return [ref, seen];
}

/**
 * ONE playhead for several <video>s (the compare page). The first video that exists is the leader: `time`
 * follows it, and the others are nudged back into step whenever they drift more than a tenth of a second
 * (two videos started together slowly drift apart; seeking every frame would stutter).
 */
export function useLinkedClock(videos: React.RefObject<HTMLVideoElement | null>[]) {
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  // The array is new on every render; the refs inside it are stable, so keep the latest list in a ref.
  const list = useRef(videos);
  useEffect(() => {
    list.current = videos;
  });
  const all = () => list.current.map((r) => r.current).filter((v): v is HTMLVideoElement => v != null);

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const tick = () => {
      const [lead, ...rest] = all();
      if (!lead) return;
      const t = lead.currentTime;
      if (t >= WINDOW || lead.ended) {
        all().forEach((v) => v.pause());
        setPlaying(false);
        setTime(Math.min(WINDOW, t));
        return;
      }
      for (const v of rest) if (Math.abs(v.currentTime - t) > 0.1 && t < (v.duration || WINDOW)) setVideoTime(v, t);
      setTime(t);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing]);

  const seek = useCallback((t: number) => {
    for (const v of all()) setVideoTime(v, Math.min(t, Math.max(0, (v.duration || WINDOW) - 0.05)));
    setTime(t);
  }, []);
  const pause = useCallback(() => {
    all().forEach((v) => v.pause());
    setPlaying(false);
  }, []);
  const play = useCallback(() => {
    const vs = all();
    if (!vs.length) return;
    const start = vs[0].currentTime >= WINDOW - 0.1 ? 0 : vs[0].currentTime;
    vs.forEach((v) => setVideoTime(v, start));
    void Promise.all(vs.map((v) => v.play())).then(
      () => setPlaying(true),
      () => setPlaying(false),
    );
  }, []);

  return { time, playing, seek, play, pause };
}
