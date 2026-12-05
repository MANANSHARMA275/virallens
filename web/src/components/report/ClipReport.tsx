"use client";

import { useMemo, useRef, useState } from "react";

import Timeline from "@/components/timeline/Timeline";
import type { AnalyzeResult } from "@/lib/api";
import { timecode } from "@/lib/media";
import { firstCutMarker, silenceShades, WINDOW, type Marker, type Moment, type Shade } from "@/lib/moments";
import { useSeenOnce, useSweep, useVideoClock } from "@/lib/playback";
import type { Clip } from "@/lib/useClip";

import { SimilarTable, SmallPrint, TipList } from "./Details";
import ReasonBars from "./ReasonBars";
import ScoreBand from "./ScoreBand";

/** Markers and shaded stretches for one clip: API values, placed with the browser's own waveform. */
export function marks(result: AnalyzeResult | null, clip: Clip): { markers: Marker[]; shades: Shade[] } {
  if (!result) return { markers: [], shades: [] };
  const markers: Marker[] = [];
  const cut = firstCutMarker(result.video);
  if (cut) markers.push(cut);
  if (clip.loudest != null) markers.push({ id: "loud", t: clip.loudest, label: "Loudest" });
  return { markers, shades: silenceShades(clip.silent, result.video.silence_share_first3s) };
}

/** The play / pause button and the current timecode, above a timeline. */
export function Transport({
  playing,
  onToggle,
  time,
  disabled,
  label = "first 5 s",
}: {
  playing: boolean;
  onToggle: () => void;
  time: number;
  disabled?: boolean;
  label?: string;
}) {
  return (
    <div className="flex items-center gap-4 text-sm">
      <button
        type="button"
        onClick={onToggle}
        disabled={disabled}
        className="inline-flex items-center gap-2 text-fg disabled:text-muted"
        aria-label={playing ? "Pause" : `Play the ${label}`}
      >
        <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true" fill="currentColor">
          {playing ? <path d="M2 1h3v10H2zM7 1h3v10H7z" /> : <path d="M2 1l9 5-9 5z" />}
        </svg>
        {playing ? "Pause" : `Play the ${label}`}
      </button>
      <span className="num text-muted">
        {timecode(time)} / {timecode(WINDOW)}
      </span>
    </div>
  );
}

/**
 * The report for one video: preview + score, the timeline, then what moved the score, tips, similar
 * videos and the small print. Before there is a result it shows the video and its timeline only.
 */
export default function ClipReport({
  clip,
  result,
  name,
  status,
}: {
  clip: Clip;
  result: AnalyzeResult | null;
  name: string;
  status?: React.ReactNode; // shown where the score goes while there is no result
}) {
  const video = useRef<HTMLVideoElement>(null);
  const clock = useVideoClock(video);
  // The sweep and the count-up start when the report is first on screen (on Home it is below the hero).
  const [box, seen] = useSeenOnce<HTMLDivElement>();
  const reveal = useSweep(seen ? result : null);
  const sweeping = result != null && reveal < WINDOW;
  const [point, setPoint] = useState<Moment | null>(null);
  const { markers, shades } = useMemo(() => marks(result, clip), [result, clip]);
  const seek = (t: number) => {
    clock.pause();
    clock.seek(t);
  };

  return (
    <div ref={box} className="space-y-8">
      <div className="grid grid-cols-[96px_1fr] items-start gap-5 md:grid-cols-[140px_1fr] md:gap-8">
        <div className="overflow-hidden rounded-[4px] bg-panel" style={{ aspectRatio: clip.strip?.aspect ?? 9 / 16 }}>
          {clip.url && (
            <video
              ref={video}
              src={clip.url}
              muted
              playsInline
              preload="auto"
              className="h-full w-full object-cover"
              aria-label={`Preview of ${name}`}
              onPause={() => clock.setPlaying(false)}
            />
          )}
        </div>
        <div className="min-w-0">{result ? <ScoreBand result={result} animate={seen} /> : status}</div>
      </div>

      {result && result.warnings.length > 0 && (
        <ul className="space-y-1 border-l-2 border-hurts pl-3 text-sm">
          {result.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}

      <section aria-label="First 5 seconds" className="space-y-3">
        <Transport
          playing={clock.playing}
          onToggle={clock.playing ? clock.pause : clock.play}
          time={sweeping ? reveal : clock.time}
          disabled={!clip.strip}
        />
        <Timeline
          label={`First 5 seconds of ${name}`}
          strip={clip.strip}
          wave={clip.wave}
          markers={markers}
          shades={shades}
          time={sweeping ? reveal : clock.time}
          onSeek={seek}
          reveal={reveal}
          highlight={point}
          busy={clip.reading}
        />
        {clip.error && (
          <p role="alert" className="text-sm text-hurts">
            {clip.error} The analysis can still run; only the preview needs the browser to read the file.
          </p>
        )}
        {result && (
          <p className="text-sm text-muted">
            Red: the first cut. Shaded: silent stretches in the first 3 seconds (quieter than −40 dB, the same rule the
            model uses). Point at a reason below to see its moment.
          </p>
        )}
      </section>

      {result && (
        <>
          <ReasonBars result={result} onPoint={setPoint} onSeek={seek} />
          <TipList result={result} onSeek={seek} />
          <SimilarTable result={result} />
          <SmallPrint result={result} />
        </>
      )}
    </div>
  );
}
