"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";

import { marks, Transport } from "@/components/report/ClipReport";
import ScoreBand from "@/components/report/ScoreBand";
import Timeline from "@/components/timeline/Timeline";
import { ApiError, checkFile, compare, waitForJob, type AnalyzeResult, type CompareResult, type JobStatus } from "@/lib/api";
import { compareHeadline, compareSentence } from "@/lib/compare";
import { WINDOW } from "@/lib/moments";
import { useLinkedClock, useSeenOnce, useSweep } from "@/lib/playback";
import { site } from "@/lib/site";
import { useClip, type Clip } from "@/lib/useClip";

import { DropArea, FilePick, STATUS_TEXT, useElapsed } from "./AnalyzeTool";

type Side = "a" | "b";
const P = site.final.pair_accuracy; // measured on validation pairs (results/final.json, via site.json)
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
const NAME: Record<Side, string> = { a: "Edit A", b: "Edit B" };

/** One edit's timeline: the drop target while empty, then its frames, sound and markers. */
function EditTimeline({
  side,
  clip,
  result,
  time,
  reveal,
  onSeek,
  onFile,
}: {
  side: Side;
  clip: Clip;
  result: AnalyzeResult | null;
  time: number;
  reveal: number;
  onSeek: (t: number) => void;
  onFile: (f: File) => void;
}) {
  const { markers, shades } = useMemo(() => marks(result, clip), [result, clip]);
  if (!clip.url) {
    return (
      <div>
        <p className="mb-1 text-sm font-medium">{NAME[side]}</p>
        <DropArea onFile={onFile} label={`Choose ${NAME[side]}, or drop it here`}>
          <Timeline
            label={`Empty timeline for ${NAME[side]}`}
            strip={null}
            wave={null}
            compact
            empty={
              <span className="rounded-[4px] bg-bg/85 px-3 py-2 text-fg">
                The first 5 seconds of {NAME[side]} will appear here. Drop a video, or click to choose one.
              </span>
            }
          />
        </DropArea>
      </div>
    );
  }
  return (
    <div>
      <p className="mb-1 text-sm font-medium">{NAME[side]}</p>
      <Timeline
        label={`First 5 seconds of ${NAME[side]}`}
        strip={clip.strip}
        wave={clip.wave}
        markers={markers}
        shades={shades}
        time={time}
        onSeek={onSeek}
        reveal={reveal}
        busy={clip.reading}
        compact
      />
    </div>
  );
}

/** A small preview (it plays in step with the other edit) beside that edit's score. */
function EditScore({
  side,
  clip,
  result,
  video,
  winner,
  seen,
}: {
  side: Side;
  clip: Clip;
  result: AnalyzeResult | null;
  video: React.RefObject<HTMLVideoElement | null>;
  winner: boolean;
  seen: boolean;
}) {
  return (
    <div className={`grid grid-cols-[64px_1fr] items-start gap-4 border-t-2 pt-4 md:grid-cols-[80px_1fr] ${winner ? "border-red" : "border-line"}`}>
      <div className="overflow-hidden rounded-[4px] bg-panel" style={{ aspectRatio: clip.strip?.aspect ?? 9 / 16 }}>
        {clip.url && <video ref={video} src={clip.url} muted playsInline preload="auto" className="h-full w-full object-cover" aria-label={`Preview of ${NAME[side]}`} />}
      </div>
      <div className="min-w-0">
        {result ? (
          <ScoreBand result={result} animate={seen} title={NAME[side]} compact />
        ) : (
          <>
            <p className="text-sm text-muted">{NAME[side]}</p>
            <p className="heading mt-1 text-lg text-muted">{clip.url ? "Not compared yet" : "No video yet"}</p>
          </>
        )}
      </div>
    </div>
  );
}

export default function CompareTool() {
  const [files, setFiles] = useState<Record<Side, File | null>>({ a: null, b: null });
  const [status, setStatus] = useState<JobStatus | "uploading" | null>(null);
  const [since, setSince] = useState<number | null>(null);
  const [result, setResult] = useState<CompareResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);
  const clipA = useClip(files.a);
  const clipB = useClip(files.b);
  const videoA = useRef<HTMLVideoElement>(null);
  const videoB = useRef<HTMLVideoElement>(null);
  // ONE playhead: both timelines show the same moment, and both previews play together.
  const clock = useLinkedClock([videoA, videoB]);
  const [box, seen] = useSeenOnce<HTMLDivElement>();
  const reveal = useSweep(seen ? result : null);
  const sweeping = result != null && reveal < WINDOW;
  const time = sweeping ? reveal : clock.time;
  const elapsed = useElapsed(since);
  const busy = status === "uploading" || status === "queued" || status === "running";
  const c = result?.comparison;
  const head = c ? compareHeadline(c) : null; // follows the 12-point rule, so a "winner" is only marked past it

  useEffect(() => () => abort.current?.abort(), []); // stop polling if the page is left

  const choose = (side: Side) => (f: File) => {
    const problem = checkFile(f);
    setError(problem);
    if (problem) return;
    clock.pause();
    setFiles((prev) => ({ ...prev, [side]: f }));
    setResult(null);
    setStatus(null);
  };

  const seek = (t: number) => {
    clock.pause();
    clock.seek(t);
  };

  // Same early length check as /analyze, for each edit (the API checks again).
  const lengthProblem = (["a", "b"] as const)
    .map((s) => {
      const d = (s === "a" ? clipA : clipB).strip?.duration;
      return d != null && (d < 5 || d > 90) ? `${NAME[s]} is ${d.toFixed(1)} s long; videos must be 5 to 90 seconds.` : null;
    })
    .find(Boolean);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!files.a || !files.b || busy) return;
    setError(null);
    setResult(null);
    setStatus("uploading");
    setSince(Date.now());
    abort.current = new AbortController();
    try {
      const { job_id } = await compare(files.a, files.b);
      setStatus("queued");
      setResult(await waitForJob<CompareResult>(job_id, setStatus, { signal: abort.current.signal }));
      setStatus("done");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
      setStatus("failed");
    } finally {
      setSince(null);
    }
  }

  return (
    <div className="mx-auto grid max-w-[1280px] gap-10 px-5 py-8 md:grid-cols-12 md:gap-8 md:px-8 md:py-10">
      <form onSubmit={submit} className="space-y-6 md:col-span-4 md:border-r md:border-line md:pr-8 lg:col-span-3">
        <div>
          <h1 className="heading text-xl">Compare two edits</h1>
          <p className="mt-2 text-sm text-muted">
            Two versions of the same video, for example with a different first shot. Each is an .mp4 or .mov, 5 to 90
            seconds, up to 100 MB.
          </p>
        </div>

        {(["a", "b"] as const).map((s) => (
          <div key={s}>
            <p className="mb-1 text-sm text-muted">{NAME[s]}</p>
            <FilePick id={`compare-${s}`} label={`${NAME[s]} video file`} file={files[s]} onFile={choose(s)} disabled={busy} />
          </div>
        ))}

        <div className="space-y-3">
          <button type="submit" className="btn-primary" disabled={!files.a || !files.b || busy || Boolean(lengthProblem)}>
            {busy ? "Comparing…" : "Compare"}
          </button>
          {busy && status && (
            <p className="text-sm text-muted" aria-live="polite">
              {STATUS_TEXT[status]} both edits… <span className="num">{elapsed}</span> s
            </p>
          )}
          {(error || lengthProblem) && (
            <p role="alert" className="text-sm text-hurts">
              {error ?? lengthProblem}
            </p>
          )}
        </div>

        <p className="text-sm text-muted">
          Both videos are used only for this comparison and deleted straight after. The model can only tell two
          openings apart when their scores differ by enough; when they don&rsquo;t, it says so.
        </p>
      </form>

      <div ref={box} className="min-w-0 space-y-8 md:col-span-8 lg:col-span-9">
        <section aria-live="polite" aria-label="Verdict">
          {c ? (
            <>
              <p className="heading text-xl md:text-2xl">{compareSentence(c)}</p>
              <p className="mt-2 max-w-2xl text-sm text-muted">
                On {P.pairs.toLocaleString("en-US")} pairs of videos the model had not trained on, it put the stronger
                opening first only {pct(P.below_lowest)} to {pct(P.below_highest)} of the time when the scores were under{" "}
                {c.threshold_points} points apart (a coin flip gets 50%), so below that it doesn&rsquo;t pick one.
              </p>
            </>
          ) : (
            <p className="text-sm text-muted">
              Choose both edits, then press Compare. The verdict appears here, then each score and where they differ.
            </p>
          )}
        </section>

        <div className="grid gap-6 sm:grid-cols-2">
          <EditScore side="a" clip={clipA} result={result?.a ?? null} video={videoA} winner={head === "Edit A wins"} seen={seen} />
          <EditScore side="b" clip={clipB} result={result?.b ?? null} video={videoB} winner={head === "Edit B wins"} seen={seen} />
        </div>

        <section aria-label="First 5 seconds of both edits" className="space-y-4">
          <Transport
            playing={clock.playing}
            onToggle={clock.playing ? clock.pause : clock.play}
            time={time}
            disabled={!clipA.strip && !clipB.strip}
            label="first 5 s of both edits"
          />
          {/* One scroll strip for both on narrow screens, so the shared playhead stays lined up. */}
          <div className="overflow-x-auto">
            <div className="min-w-[600px] space-y-4">
              <EditTimeline side="a" clip={clipA} result={result?.a ?? null} time={time} reveal={reveal} onSeek={seek} onFile={choose("a")} />
              <EditTimeline side="b" clip={clipB} result={result?.b ?? null} time={time} reveal={reveal} onSeek={seek} onFile={choose("b")} />
            </div>
          </div>
          {result && (
            <p className="text-sm text-muted">
              One playhead runs through both edits. Red: each edit&rsquo;s first cut. Shaded: silent stretches in the
              first 3 seconds.
            </p>
          )}
        </section>

        {c && (
          <section aria-labelledby="why-title">
            <h2 id="why-title" className="heading text-lg">
              Where the difference comes from
            </h2>
            {c.why.length ? (
              <ul className="mt-3 divide-y divide-line border-y border-line">
                {c.why.map((w) => (
                  <li key={w} className="py-3">
                    {w}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-muted">No single reason stands out: the two openings look alike to the model.</p>
            )}
            <p className="mt-4 text-sm text-muted">
              For the full breakdown of either edit (every reason, tips, similar videos), use{" "}
              <Link href="/analyze" className="link">
                Analyze
              </Link>
              . {result?.a.disclaimer}
            </p>
          </section>
        )}
      </div>
    </div>
  );
}
