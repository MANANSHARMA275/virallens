"use client";

import { useEffect, useMemo, useState } from "react";

import { readStrip, readWaveform, silentStretches, loudestMoment, type Strip, type Waveform } from "./media";

export interface Clip {
  url: string | null; // for the <video> preview
  strip: Strip | null;
  wave: Waveform | null;
  silent: [number, number][]; // stretches under -40 dB in the first 3 s
  loudest: number | null;
  reading: boolean;
  error: string | null;
}

interface Read {
  src: File | string;
  strip: Strip | null;
  wave: Waveform | null;
  error: string | null;
  done: boolean; // the waveform step has finished (a video without sound has wave = null)
}

/**
 * Everything the timeline needs from a video, read in the browser: frames first (they show up quickly),
 * then the waveform. `src` is the user's File or a URL (the home page's made-up example clip).
 */
export function useClip(src: File | string | null): Clip {
  const url = useMemo(() => (src instanceof File ? URL.createObjectURL(src) : src), [src]);
  useEffect(
    () => () => {
      if (src instanceof File && url) URL.revokeObjectURL(url); // free the preview's memory
    },
    [src, url],
  );

  // The result is stored together with the source it belongs to, so a stale read is simply ignored
  // (and "reading" is derived: no setState is needed when a new video starts).
  const [read, setRead] = useState<Read | null>(null);
  useEffect(() => {
    if (!src) return;
    let live = true;
    (async () => {
      try {
        const strip = await readStrip(src);
        if (!live) return;
        setRead({ src, strip, wave: null, error: null, done: false });
        const wave = await readWaveform(src).catch(() => null);
        if (live) setRead({ src, strip, wave, error: null, done: true });
      } catch (e) {
        if (live) setRead({ src, strip: null, wave: null, error: e instanceof Error ? e.message : "This video can't be read.", done: true });
      }
    })();
    return () => {
      live = false;
    };
  }, [src]);

  const mine = read && read.src === src ? read : null;
  const wave = mine?.wave ?? null;
  return {
    url,
    strip: mine?.strip ?? null,
    wave,
    silent: wave ? silentStretches(wave, 0, 3) : [],
    loudest: wave ? loudestMoment(wave) : null,
    reading: Boolean(src) && !mine?.done,
    error: mine?.error ?? null,
  };
}
