/**
 * Turns an API result (plus the browser's own waveform) into things drawn on the 0-5 s timeline:
 * markers at exact moments and shaded stretches. Pure functions, so they are unit-tested (moments.test.ts).
 *
 * Where each mark comes from:
 *   first cut        API  video.seconds_to_first_cut
 *   silent stretches browser waveform, with the server's -40 dB rule; the share shown is the API's number
 *   loudest moment   browser waveform
 *   "first 3 s"      the span that every *_first3s reason describes
 */
import type { AnalyzeResult, Reason } from "./api.ts";

export const WINDOW = 5;
export const HOOK_S = 3; // the API's "first 3 seconds"

export type Moment = { kind: "at"; t: number } | { kind: "span"; from: number; to: number };

export interface Marker {
  id: string;
  t: number;
  label: string;
  key?: boolean; // the red key marker (the first cut)
  beyond?: boolean; // the real moment is after the 5 s window: drawn at the right edge with an arrow
}
export interface Shade {
  id: string;
  from: number;
  to: number;
  label: string;
}

/** Which moment of the video a reason is about (null: it isn't about a moment, e.g. the title). */
export function reasonMoment(r: Pick<Reason, "feature">, video: AnalyzeResult["video"]): Moment | null {
  if (r.feature === "seconds_to_first_cut") {
    const t = video.seconds_to_first_cut;
    return t == null ? null : { kind: "at", t: Math.min(t, WINDOW) };
  }
  if (r.feature.endsWith("_first3s")) return { kind: "span", from: 0, to: HOOK_S };
  return null;
}

/** The first-cut marker. The server reports "no cut" as a first cut at the video's end. */
export function firstCutMarker(video: AnalyzeResult["video"]): Marker | null {
  const t = video.seconds_to_first_cut;
  if (t == null) return null;
  const noCut = video.duration_s != null && t >= video.duration_s - 0.05;
  if (noCut) return { id: "cut", t: WINDOW, label: "No cut in the video", key: true, beyond: true };
  if (t > WINDOW) return { id: "cut", t: WINDOW, label: `First cut at ${t.toFixed(1)} s`, key: true, beyond: true };
  return { id: "cut", t, label: "First cut", key: true };
}

/** "Silent" shades: the browser's stretches, labelled with the API's share of the first 3 s. */
export function silenceShades(stretches: [number, number][], share: number | null): Shade[] {
  const pct = share == null ? null : Math.round(share * 100);
  return stretches.map(([from, to], i) => ({
    id: `silence-${i}`,
    from,
    to,
    label: pct == null ? "Silent" : `Silent (${pct}% of the first 3 s)`,
  }));
}

/**
 * Link each tip to the reason it is about, by the words it uses. The rule-based tips are each written
 * from one top reason (explain.py), so the first reason whose words appear in the tip is that reason.
 */
const WORDS: [RegExp, RegExp][] = [
  [/^seconds_to_first_cut|^cuts/, /\bcut/i],
  [/^silence/, /silen/i],
  [/^loudness/, /loud|\bdB\b/i],
  [/^motion/, /movement|motion|moves/i],
  [/^brightness/, /bright/i],
  [/^contrast/, /contrast/i],
  [/^text_score|^title|^description|^has_title|^has_description|^hashtag/, /title|description|caption|hashtag/i],
  [/^clip_pc/, /visual|image|looks like|picture/i],
  [/^tempo/, /tempo|BPM|music/i],
  [/^duration/, /length|long|short/i],
];
export function tipReason(tip: string, reasons: Pick<Reason, "feature">[]): number {
  return reasons.findIndex((r) => WORDS.some(([f, w]) => f.test(r.feature) && w.test(tip)));
}

/** One plain sentence: what the reason measures, then how much it moved this video's score. */
const MEANS: Record<string, string> = {
  clip_pc: "What the frames show, as an image model sees them",
  text_score: "How strong your title and description are on their own",
  seconds_to_first_cut: "When the picture first cuts to a new shot",
  cuts_first3s: "How many cuts happen in the first 3 seconds",
  cuts_per_min: "How fast the edit is overall",
  cuts: "How many cuts the whole video has",
  motion_first3s: "How much the picture moves in the first 3 seconds",
  motion: "How much the picture moves overall",
  brightness_first3s: "How bright the first 3 seconds are",
  brightness: "How bright the video is overall",
  contrast_first3s: "How much contrast the first 3 seconds have",
  loudness_db_first3s: "How loud the first 3 seconds are",
  loudness_db_rest: "How loud the video is after the first 3 seconds",
  loudness_jump_db: "How much louder the start is than the rest",
  silence_share_first3s: "How much of the first 3 seconds is silent",
  silence_share: "How much of the video is silent",
  tempo_bpm: "The tempo of the music",
  duration_s: "How long the video is",
  has_audio: "Whether the video has sound",
  is_vertical: "Whether the video is vertical",
  has_title: "Whether there is a title",
  has_description: "Whether there is a description",
  title_length: "How long the title is",
  description_length: "How long the description is",
  hashtag_count: "How many hashtags there are",
};
export function reasonSentence(r: Pick<Reason, "feature" | "effect_points">): string {
  const key = Object.keys(MEANS).find((k) => r.feature === k || r.feature.startsWith(`${k}_`));
  const moved = `${r.effect_points >= 0 ? "raised" : "lowered"} this score by about ${Math.abs(r.effect_points).toFixed(1)} points`;
  return key ? `${MEANS[key]}; here it ${moved}.` : `Here it ${moved}.`;
}

/** "+2.6" / "−1.6" with a real minus sign, so the sign is readable without the colour. */
export function signed(points: number): string {
  return `${points >= 0 ? "+" : "−"}${Math.abs(points).toFixed(1)}`;
}
