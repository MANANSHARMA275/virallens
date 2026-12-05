"use client";

import { memo, useRef } from "react";

import { timecode, type Strip, type Waveform } from "@/lib/media";
import { WINDOW, type Marker, type Moment, type Shade } from "@/lib/moments";

/**
 * The first-5-seconds timeline: ruler with timecodes, filmstrip, waveform, markers at exact moments,
 * shaded stretches and a red playhead. Used by Home, Analyze and Compare.
 *
 * It only draws; the parent owns the time. `onSeek` makes it a slider (drag, click or arrow keys), and
 * Compare passes the same time and onSeek to two timelines, so one playhead moves both.
 * On phones the whole strip scrolls sideways inside its own box; the playhead still works there.
 */
export interface TimelineProps {
  label: string; // accessible name, e.g. "First 5 seconds of edit_a.mp4"
  strip: Strip | null;
  wave: Waveform | null;
  markers?: Marker[];
  shades?: Shade[];
  time?: number | null; // playhead position; null hides it
  onSeek?: (t: number) => void;
  /** markers and shades after this time are not shown yet (they pop in as a sweep passes them) */
  reveal?: number;
  /** the moment of the reason the user is pointing at: drawn as a bracket or a highlighted marker */
  highlight?: Moment | null;
  /** shown over empty frame slots before there is a video */
  empty?: React.ReactNode;
  busy?: boolean;
  compact?: boolean; // smaller rows (Compare, Home)
}

const pct = (t: number) => `${(Math.max(0, Math.min(WINDOW, t)) / WINDOW) * 100}%`;
const SLOTS = 10;

const Ruler = memo(function Ruler() {
  return (
    <div className="relative h-6 border-b border-line">
      {Array.from({ length: WINDOW * 2 + 1 }, (_, i) => i / 2).map((t) => (
        <span key={t} className="absolute bottom-0 h-full" style={{ left: pct(t) }}>
          <span className={`absolute bottom-0 w-px bg-line ${t % 1 === 0 ? "h-2.5" : "h-1.5"}`} />
          {t % 1 === 0 && (
            <span
              className={`num absolute top-0 text-[12px] leading-none text-muted ${
                t === 0 ? "" : t === WINDOW ? "-translate-x-full" : "-translate-x-1/2"
              }`}
            >
              {timecode(t).slice(0, 5)}
            </span>
          )}
        </span>
      ))}
    </div>
  );
});

const Filmstrip = memo(function Filmstrip({
  strip,
  stripH,
  busy,
  empty,
}: {
  strip: Strip | null;
  stripH: number;
  busy: boolean;
  empty?: React.ReactNode;
}) {
  return (
    <div className="relative flex overflow-hidden bg-panel" style={{ height: stripH }}>
      {strip
        ? strip.frames.map((f, i) => (
            // eslint-disable-next-line @next/next/no-img-element -- data URLs made in the browser
            <img
              key={i}
              src={f}
              alt=""
              draggable={false}
              className="h-full shrink-0 border-r border-bg object-cover"
              style={{ width: `${(strip.window / WINDOW / strip.frames.length) * 100}%` }}
            />
          ))
        : Array.from({ length: SLOTS }, (_, i) => (
            <span key={i} className={`h-full flex-1 border-r border-bg ${busy ? "animate-pulse" : ""}`} />
          ))}
      {strip && strip.window < WINDOW && (
        <span className="flex flex-1 items-center justify-center text-sm text-muted">
          The video ends at <span className="num ml-1">{timecode(strip.duration)}</span>
        </span>
      )}
      {!strip && empty && <div className="absolute inset-0 flex items-center justify-center p-4 text-center">{empty}</div>}
    </div>
  );
});

const WaveRow = memo(function WaveRow({
  wave,
  waveH,
  hasStrip,
  busy,
}: {
  wave: Waveform | null;
  waveH: number;
  hasStrip: boolean;
  busy: boolean;
}) {
  return (
    <div className="relative border-t border-line" style={{ height: waveH }}>
      {wave ? (
        <svg
          viewBox={`0 0 ${wave.peaks.length} 100`}
          preserveAspectRatio="none"
          className="absolute inset-0 h-full w-full"
          aria-hidden="true"
        >
          <path
            d={wave.peaks.map((p, i) => `M${i + 0.5} ${50 - Math.max(1, p * 48)}V${50 + Math.max(1, p * 48)}`).join("")}
            stroke="var(--muted)"
            strokeWidth="0.6"
            vectorEffect="non-scaling-stroke"
            fill="none"
          />
        </svg>
      ) : (
        <span className="absolute inset-x-0 top-1/2 h-px bg-line" />
      )}
      {hasStrip && !wave && !busy && (
        <span className="absolute inset-0 flex items-center pl-2 text-sm text-muted">No sound</span>
      )}
    </div>
  );
});


export default function Timeline({
  label,
  strip,
  wave,
  markers = [],
  shades = [],
  time = null,
  onSeek,
  reveal = WINDOW,
  highlight = null,
  empty,
  busy = false,
  compact = false,
}: TimelineProps) {
  const track = useRef<HTMLDivElement>(null);
  const stripH = compact ? 64 : 88;
  const waveH = compact ? 36 : 48;

  const timeAt = (clientX: number) => {
    const r = track.current!.getBoundingClientRect();
    return Math.round(Math.max(0, Math.min(1, (clientX - r.left) / r.width)) * WINDOW * 10) / 10;
  };
  const onPointer = (e: React.PointerEvent) => {
    if (!onSeek || (e.type === "pointermove" && e.buttons !== 1)) return;
    if (e.type === "pointerdown") (e.target as Element).setPointerCapture?.(e.pointerId);
    onSeek(timeAt(e.clientX));
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (!onSeek || time == null) return;
    const step = { ArrowRight: 0.1, ArrowLeft: -0.1, PageUp: 1, PageDown: -1 }[e.key];
    if (step != null) onSeek(Math.round(Math.max(0, Math.min(WINDOW, time + step)) * 10) / 10);
    else if (e.key === "Home") onSeek(0);
    else if (e.key === "End") onSeek(WINDOW);
    else return;
    e.preventDefault();
  };

  const shown = markers.filter((m) => m.t <= reveal + 1e-6);
  const shownShades = shades.filter((s) => s.from <= reveal + 1e-6);
  // Labels of markers close together go on two rows so they don't overlap.
  const rows = shown
    .slice()
    .sort((a, b) => a.t - b.t)
    .map((m, i, arr) => ({ m, row: i > 0 && m.t - arr[i - 1].t < 1.1 ? 1 : 0 }));

  const interactive = Boolean(onSeek) && strip != null;

  return (
    <div className="overflow-x-auto overscroll-x-contain" aria-busy={busy || undefined}>
      <div className="relative min-w-[600px] select-none">
        {/* marker labels */}
        <div className="relative h-11 text-sm" aria-hidden={shown.length === 0}>
          {rows.map(({ m, row }) => (
            <span
              key={m.id}
              className={`absolute flex items-center gap-1 whitespace-nowrap transition-opacity duration-300 ${
                m.beyond ? "-translate-x-full pr-1" : "-translate-x-1/2"
              } ${m.key ? "text-red-ink" : "text-muted"} ${
                highlight?.kind === "at" && Math.abs(highlight.t - m.t) < 0.05 ? "font-medium text-fg" : ""
              }`}
              style={{ left: pct(m.t), top: row === 0 ? 0 : 20 }}
            >
              {m.label}
              {!m.beyond && <span className="num">{timecode(m.t)}</span>}
              {m.beyond && <span aria-hidden="true">→</span>}
            </span>
          ))}
        </div>

        <div
          ref={track}
          className={`relative ${interactive ? "cursor-ew-resize touch-pan-y" : ""}`}
          {...(interactive
            ? {
                role: "slider",
                tabIndex: 0,
                "aria-label": label,
                "aria-valuemin": 0,
                "aria-valuemax": WINDOW,
                "aria-valuenow": time ?? 0,
                "aria-valuetext": timecode(time ?? 0),
                onPointerDown: onPointer,
                onPointerMove: onPointer,
                onKeyDown: onKey,
              }
            : { role: "img", "aria-label": label })}
        >
          {/* The parts that don't change while the playhead moves are memoised (memo): during playback the
              time changes 60 times a second, and redrawing 10 frames and a 250-line waveform each time was
              the main cost on phones. */}
          <Ruler />
          <Filmstrip strip={strip} stripH={stripH} busy={busy} empty={empty} />
          <WaveRow wave={wave} waveH={waveH} hasStrip={strip != null} busy={busy} />

          {/* shaded stretches (silence): over the waveform only, since silence is about the sound */}
          {shownShades.map((s) => (
            <span
              key={s.id}
              title={s.label}
              className="pointer-events-none absolute bottom-0 bg-fg/20 transition-opacity duration-300"
              style={{ left: pct(s.from), width: `calc(${pct(s.to)} - ${pct(s.from)})`, top: 24 + stripH }}
            />
          ))}

          {/* the reason being pointed at: a bracket over its span */}
          {highlight?.kind === "span" && (
            <span
              className="pointer-events-none absolute bottom-0 border-x-2 border-t-2 border-fg/70"
              style={{ left: pct(highlight.from), width: `calc(${pct(highlight.to)} - ${pct(highlight.from)})`, top: 24 }}
            />
          )}

          {/* marker lines */}
          {shown.map((m) => (
            <span
              key={m.id}
              className={`pointer-events-none absolute top-0 bottom-0 w-px ${m.key ? "bg-red" : "bg-fg/60"} ${
                m.beyond ? "-translate-x-full" : ""
              }`}
              style={{ left: pct(m.t) }}
            />
          ))}

          {/* the playhead */}
          {time != null && (
            <span className="pointer-events-none absolute top-0 bottom-0 z-10 w-0.5 -translate-x-1/2 bg-red" style={{ left: pct(time) }}>
              {/* the timecode tag stays inside the strip at both ends */}
              <span
                className={`num absolute -top-0.5 rounded-[3px] bg-red px-1 text-[12px] leading-5 text-[#161719] ${
                  time < 0.4 ? "left-0" : time > WINDOW - 0.4 ? "right-0" : "left-1/2 -translate-x-1/2"
                }`}
              >
                {timecode(time)}
              </span>
            </span>
          )}
        </div>
      </div>
      {/* the silent stretches, in words, for people who can't see the shading */}
      {shownShades.length > 0 && <p className="sr-only">{shownShades.map((s) => `${s.label} from ${timecode(s.from)} to ${timecode(s.to)}`).join("; ")}</p>}
    </div>
  );
}
