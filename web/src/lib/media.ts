/**
 * The first 5 seconds of a video, read IN THE BROWSER: filmstrip frames (video element + canvas) and a
 * waveform (Web Audio API). Nothing is uploaded for this; the API call is separate and unchanged.
 *
 * Works for a user's File and for a URL (the made-up example clip on the home page), so the example and
 * a real upload go through the same code.
 */

export const WINDOW_S = 5; // the timeline always shows 0-5 s
export const SILENCE_DB = -40; // same rule as the server (features/audio.py): quieter than this = silence

export interface Waveform {
  /** peak amplitude 0-1 per bin, for drawing */
  peaks: number[];
  /** loudness in dBFS per bin, for silence and loud moments */
  db: number[];
  /** seconds per bin */
  binS: number;
}

export interface Strip {
  frames: string[]; // JPEG data URLs, evenly spaced over the window
  frameTimes: number[];
  duration: number; // the whole video's length
  window: number; // min(5, duration)
  aspect: number; // width / height of the video
}

type Source = File | string;
const urlOf = (src: Source) => (typeof src === "string" ? { url: src, revoke: false } : { url: URL.createObjectURL(src), revoke: true });

function once<K extends keyof HTMLVideoElementEventMap>(v: HTMLVideoElement, ev: K, timeoutMs = 8000) {
  return new Promise<void>((resolve, reject) => {
    const t = setTimeout(() => reject(new Error(`video: no ${ev}`)), timeoutMs);
    v.addEventListener(
      ev,
      () => {
        clearTimeout(t);
        resolve();
      },
      { once: true },
    );
    v.addEventListener("error", () => reject(new Error("This video can't be read in the browser.")), { once: true });
  });
}

/** `count` frames between 0 and min(5 s, duration), each `height` px tall. */
export async function readStrip(src: Source, { count = 10, height = 96 }: { count?: number; height?: number } = {}): Promise<Strip> {
  const { url, revoke } = urlOf(src);
  const v = document.createElement("video");
  v.muted = true;
  v.playsInline = true;
  v.preload = "auto";
  v.crossOrigin = "anonymous";
  v.src = url;
  try {
    await once(v, "loadeddata");
    const duration = v.duration;
    const window = Math.min(WINDOW_S, duration);
    const aspect = v.videoWidth / v.videoHeight || 9 / 16;
    const canvas = document.createElement("canvas");
    canvas.height = height * 2; // 2x for sharp thumbnails on retina screens
    canvas.width = Math.round(canvas.height * aspect);
    const ctx = canvas.getContext("2d")!;
    const frames: string[] = [];
    const frameTimes: number[] = [];
    for (let i = 0; i < count; i++) {
      // the middle of each slot, so frame i stands for the stretch it is drawn over
      const t = ((i + 0.5) / count) * window;
      v.currentTime = t;
      await once(v, "seeked");
      ctx.drawImage(v, 0, 0, canvas.width, canvas.height);
      frames.push(canvas.toDataURL("image/jpeg", 0.7));
      frameTimes.push(t);
    }
    return { frames, frameTimes, duration, window, aspect };
  } finally {
    v.removeAttribute("src");
    v.load();
    if (revoke) URL.revokeObjectURL(url);
  }
}

/** Peaks and loudness of the first 5 s in `bins` slices; null if the video has no sound. */
export async function readWaveform(src: Source, bins = 250): Promise<Waveform | null> {
  const buf = typeof src === "string" ? await (await fetch(src)).arrayBuffer() : await src.arrayBuffer();
  const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  const ctx = new Ctx();
  try {
    let audio: AudioBuffer;
    try {
      audio = await ctx.decodeAudioData(buf);
    } catch {
      return null; // no audio track (or a codec the browser can't decode)
    }
    const data = audio.getChannelData(0);
    const n = Math.min(data.length, Math.floor(WINDOW_S * audio.sampleRate));
    if (n < audio.sampleRate / 2) return null; // under half a second of sound: same as the server
    const binS = WINDOW_S / bins;
    const per = Math.floor(binS * audio.sampleRate);
    const peaks: number[] = [];
    const db: number[] = [];
    for (let b = 0; b < bins; b++) {
      const start = b * per;
      if (start >= n) {
        peaks.push(0);
        db.push(-Infinity);
        continue;
      }
      let peak = 0;
      let sum = 0;
      const end = Math.min(start + per, n);
      for (let i = start; i < end; i++) {
        const s = data[i];
        peak = Math.max(peak, Math.abs(s));
        sum += s * s;
      }
      peaks.push(peak);
      db.push(10 * Math.log10(sum / (end - start) + 1e-12));
    }
    return { peaks, db, binS };
  } finally {
    void ctx.close();
  }
}

/** Stretches quieter than the server's -40 dB rule, as [start, end] seconds, inside [from, to]. */
export function silentStretches(w: Waveform, from = 0, to = 3, minS = 0.1): [number, number][] {
  const out: [number, number][] = [];
  let start: number | null = null;
  w.db.forEach((d, i) => {
    const t = i * w.binS;
    const quiet = t >= from && t < to && d < SILENCE_DB;
    if (quiet && start === null) start = t;
    if (!quiet && start !== null) {
      if (t - start >= minS) out.push([start, t]);
      start = null;
    }
  });
  if (start !== null && to - start >= minS) out.push([start, to]);
  return out;
}

/** The loudest moment of the window (the centre of the loudest bin), or null when silent. */
export function loudestMoment(w: Waveform): number | null {
  let best = -Infinity;
  let at = -1;
  w.db.forEach((d, i) => {
    if (d > best) {
      best = d;
      at = i;
    }
  });
  return at < 0 || best < SILENCE_DB ? null : (at + 0.5) * w.binS;
}

/** 2.7 -> "00:02.7" */
export function timecode(s: number): string {
  const m = Math.floor(s / 60);
  const sec = s - m * 60;
  return `${String(m).padStart(2, "0")}:${sec.toFixed(1).padStart(4, "0")}`;
}
