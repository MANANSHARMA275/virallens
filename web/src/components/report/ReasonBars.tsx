"use client";

import type { AnalyzeResult, Reason } from "@/lib/api";
import { timecode } from "@/lib/media";
import { reasonMoment, reasonSentence, signed, type Moment } from "@/lib/moments";
import { useSeenOnce } from "@/lib/playback";

/**
 * c) What moved the score: one row per reason, ranked by size, in points (TreeSHAP). Bars grow from a
 * shared zero line: teal to the right helps, amber to the left hurts, and the number always carries its
 * sign, so the colour is never the only cue. Reasons tied to a moment get a timecode button that moves
 * the playhead there; pointing at a row brackets its moment on the timeline.
 */
export default function ReasonBars({
  result,
  onPoint,
  onSeek,
}: {
  result: AnalyzeResult;
  onPoint?: (m: Moment | null) => void;
  onSeek?: (t: number) => void;
}) {
  const [ref, seen] = useSeenOnce<HTMLOListElement>();
  const reasons = [...result.reasons].sort((a, b) => Math.abs(b.effect_points) - Math.abs(a.effect_points));
  const max = Math.max(1, ...reasons.map((r) => Math.abs(r.effect_points)));

  return (
    <section aria-labelledby="reasons-title">
      <h2 id="reasons-title" className="text-lg font-medium">
        What moved the score
      </h2>
      <p className="mt-1 text-sm text-muted">Points added to or taken from this video&apos;s score, largest first.</p>
      <ol ref={ref} className="mt-4 divide-y divide-line border-y border-line">
        {reasons.map((r) => (
          <Row key={r.feature} r={r} max={max} seen={seen} moment={reasonMoment(r, result.video)} onPoint={onPoint} onSeek={onSeek} />
        ))}
      </ol>
    </section>
  );
}

function Row({
  r,
  max,
  seen,
  moment,
  onPoint,
  onSeek,
}: {
  r: Reason;
  max: number;
  seen: boolean;
  moment: Moment | null;
  onPoint?: (m: Moment | null) => void;
  onSeek?: (t: number) => void;
}) {
  const helps = r.effect_points >= 0;
  const w = (Math.abs(r.effect_points) / max) * 38; // % of the bar area: one side is 50%, minus room for the number
  const at = moment ? (moment.kind === "at" ? moment.t : moment.from) : null;
  return (
    <li
      className="grid gap-x-6 gap-y-2 py-3 md:grid-cols-[minmax(0,1fr)_minmax(0,0.9fr)]"
      onPointerEnter={() => onPoint?.(moment)}
      onPointerLeave={() => onPoint?.(null)}
    >
      <div>
        <p className="flex flex-wrap items-baseline gap-x-2">
          <span className="font-medium">{r.label}</span>
          {r.value && <span className="num text-sm text-muted">{r.value}</span>}
          {moment && onSeek && at != null && (
            <button
              type="button"
              className="num text-sm text-red-ink underline decoration-transparent underline-offset-2 hover:decoration-current"
              onClick={() => onSeek(at)}
              onFocus={() => onPoint?.(moment)}
              onBlur={() => onPoint?.(null)}
              aria-label={`Show ${r.label.toLowerCase()} on the timeline`}
            >
              {moment.kind === "at" ? timecode(moment.t) : `${timecode(moment.from)}–${timecode(moment.to)}`}
            </button>
          )}
        </p>
        <p className="mt-0.5 text-sm text-muted">{reasonSentence(r)}</p>
      </div>
      {/* the bar: zero in the middle */}
      <div className="relative flex h-7 items-center self-center" aria-hidden="true">
        <span className="absolute left-1/2 h-full w-px bg-line" />
        <span
          className={`absolute h-3 rounded-[2px] transition-[width] duration-700 ease-out ${helps ? "left-1/2 bg-helps" : "right-1/2 bg-hurts"}`}
          style={{ width: seen ? `${w}%` : 0 }}
        />
        <span
          className={`num absolute text-sm transition-opacity duration-500 ${helps ? "text-helps" : "text-hurts"} ${seen ? "opacity-100" : "opacity-0"}`}
          style={helps ? { left: `calc(50% + ${w}% + 6px)` } : { right: `calc(50% + ${w}% + 6px)` }}
        >
          {signed(r.effect_points)}
        </span>
      </div>
      <span className="sr-only">
        {helps ? "Helps" : "Hurts"}: {signed(r.effect_points)} points.
      </span>
    </li>
  );
}
