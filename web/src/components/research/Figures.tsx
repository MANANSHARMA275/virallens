"use client";

import { timecode } from "@/lib/media";
import { site } from "@/lib/site";

import { Figure } from "@/components/paper/Paper";
import { Ph } from "@/components/ui/Placeholder";

/*
 * The research page's figures. All HTML, not SVG: SVG text shrinks with the drawing on a phone, while
 * HTML text keeps its size and reflows. Every number comes from site.json. Each figure gets `seen` from
 * <Figure> and grows once, the first time it is on screen (instant with reduced motion: globals.css).
 */

const grow = "transition-transform duration-700 ease-out";

/** Figure 1: share of dead download links in each hook decile. */
export function DeadLinks({ seen }: { seen: boolean }) {
  const D = site.dataset;
  return (
    <div role="img" aria-label={`Dead links by hook decile: ${D.dead_by_decile.map((v, i) => `decile ${i + 1}, ${Math.round(v * 100)}%`).join("; ")}.`}>
      <div aria-hidden="true" className="relative ml-10 h-56 md:ml-12">
        {[0, 0.5, 1].map((t) => (
          <div key={t} className="absolute inset-x-0 border-t border-line" style={{ bottom: `${t * 100}%` }}>
            <span className="num absolute -left-10 -translate-y-1/2 text-sm text-muted md:-left-12">{t * 100}%</span>
          </div>
        ))}
        <div className="absolute inset-0 flex items-end gap-1.5 md:gap-3">
          {D.dead_by_decile.map((v, i) => (
            <div key={i} className="relative flex h-full flex-1 items-end">
              <div
                className={`w-full origin-bottom rounded-t-[2px] ${grow} bg-fg/70`}
                style={{ height: `${v * 100}%`, transform: `scaleY(${seen ? 1 : 0})`, transitionDelay: `${i * 50}ms` }}
              />
              <span
                className="num absolute inset-x-0 text-center text-sm transition-opacity duration-300"
                style={{ bottom: `calc(${v * 100}% + 4px)`, opacity: seen ? 1 : 0, transitionDelay: `${400 + i * 50}ms` }}
              >
                {Math.round(v * 100)}
                <span className="hidden md:inline">%</span>
              </span>
            </div>
          ))}
        </div>
      </div>
      <div aria-hidden="true" className="ml-10 mt-2 flex gap-1.5 md:ml-12 md:gap-3">
        {D.dead_by_decile.map((_, i) => (
          <span key={i} className="num flex-1 text-center text-sm text-muted">
            {i + 1}
          </span>
        ))}
      </div>
      <p aria-hidden="true" className="ml-10 mt-1 text-sm text-muted md:ml-12">
        Hook decile: 1 = weakest openings, 10 = strongest
      </p>
    </div>
  );
}

/** Figure 2: what the model reads from the first 5 seconds of a 10-second video. */
export function ModelWindow({ seen }: { seen: boolean }) {
  const M = site.model;
  const W = 5;
  const x = (t: number) => `${(t / W) * 100}%`;
  const inWindow = M.frame_times_10s.filter((t) => t <= W);
  const hook = M.hook_seconds;
  return (
    <div className="overflow-x-auto">
      <div className="min-w-[600px]">
        {/* ruler */}
        <div className="relative h-6 border-b border-line" aria-hidden="true">
          {Array.from({ length: W + 1 }, (_, s) => (
            <span key={s} className="num absolute top-0 text-sm text-muted" style={{ left: x(s), transform: s === W ? "translateX(-100%)" : s ? "translateX(-50%)" : undefined }}>
              {timecode(s)}
            </span>
          ))}
        </div>

        <div className="relative mt-3">
          {/* the first 3 seconds, behind every row */}
          <div className="absolute inset-y-0 left-0 bg-red-ink/10" style={{ width: x(hook) }} aria-hidden="true" />
          <div className="absolute inset-y-0 border-l border-red-ink" style={{ left: x(hook) }} aria-hidden="true" />

          <div className="relative space-y-5 py-3">
            <div>
              <p className="px-2 text-sm font-medium">
                Frames: {M.frames} per video, {M.frames_first3s} of them in the first {hook} s
              </p>
              <div className="relative mt-2 h-14">
                {inWindow.map((t, i) => (
                  <span
                    key={t}
                    className="absolute top-0 flex h-14 w-8 -translate-x-1/2 flex-col items-center justify-end rounded-[2px] border border-fg bg-bg transition-[opacity,transform] duration-300 ease-out"
                    style={{ left: x(t), opacity: seen ? 1 : 0, transform: `translate(-50%, ${seen ? 0 : 6}px)`, transitionDelay: `${i * 120}ms` }}
                  >
                    <span className="num mb-0.5 text-[11px] leading-none text-muted">{t.toFixed(1)}</span>
                  </span>
                ))}
              </div>
            </div>
            <div>
              <p className="px-2 text-sm font-medium">Sound</p>
              <div className="relative mt-2 flex h-8 text-sm">
                <span className="flex items-center px-2" style={{ width: x(hook) }}>
                  loudness and silence in the first {hook} s
                </span>
                <span className="flex items-center border-l border-line px-2 text-muted" style={{ width: x(W - hook) }}>
                  the rest: loudness, tempo
                </span>
              </div>
            </div>
            <div>
              <p className="px-2 text-sm font-medium">Picture</p>
              <div className="relative mt-2 flex h-8 text-sm">
                <span className="flex items-center px-2" style={{ width: x(hook) }}>
                  cuts, motion, contrast in the first {hook} s
                </span>
                <span className="flex items-center px-2 text-muted" style={{ width: x(W - hook) }}>
                  cuts and motion over the whole video
                </span>
              </div>
            </div>
            <div>
              <p className="px-2 text-sm font-medium">Text, not tied to a moment</p>
              <p className="mt-2 px-2 text-sm">title + description, read by the text model, become one text score</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Figure 3: the ablation. Validation Spearman per set of inputs (where every choice was made), 95% whiskers;
 * each row's test score under its label. E, the model the app uses, is the highlighted row. */
export function Ablation({ seen }: { seen: boolean }) {
  const rows = site.ablation;
  const chosen = site.final.choice;
  const max = 0.8;
  const pos = (v: number) => (Math.max(0, v) / max) * 100;
  const ci = (r: { lo: number; hi: number }) => `[${r.lo.toFixed(3)}, ${r.hi.toFixed(3)}]`;
  const ticks = [0, 0.2, 0.4, 0.6, 0.8];
  return (
    <div>
      <p className="sr-only">
        {rows.map((r) => `${r.group}, ${r.label}: validation ${r.value.toFixed(3)} ${ci(r)}, test ${r.test.value.toFixed(3)} ${ci(r.test)}`).join("; ")}
      </p>
      <ul aria-hidden="true" className="space-y-5">
        {rows.map((r, i) => {
          const hit = r.group === chosen;
          const dropped = /dropped/.test(r.label);
          return (
            <li key={r.group} className="grid gap-1.5 md:grid-cols-[19rem_1fr] md:items-center md:gap-6">
              <span>
                <span className={`block leading-snug ${hit ? "font-medium text-red-ink" : dropped ? "text-muted" : ""}`}>
                  <span className="num mr-2">{r.group}</span>
                  {r.label}
                  {hit && <span className="ml-2 text-sm whitespace-nowrap">· the app</span>}
                </span>
                <span className="num block text-sm text-muted">
                  test {r.test.value.toFixed(3)} {ci(r.test)}
                </span>
              </span>
              <span className="relative block h-6">
                {ticks.map((t) => (
                  <span key={t} className="absolute -inset-y-1 w-px bg-line" style={{ left: `${pos(t)}%` }} />
                ))}
                <span
                  className={`absolute inset-y-0 left-0 origin-left rounded-[2px] ${grow} ${hit ? "bg-red-ink" : dropped ? "bg-fg/20" : "bg-fg/45"}`}
                  style={{ width: `${pos(r.value)}%`, transform: `scaleX(${seen ? 1 : 0})`, transitionDelay: `${i * 60}ms` }}
                />
                <span
                  className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-fg transition-opacity duration-300"
                  style={{ left: `${pos(r.lo)}%`, width: `${pos(r.hi) - pos(r.lo)}%`, opacity: seen ? 1 : 0, transitionDelay: `${500 + i * 60}ms` }}
                />
                <span
                  className={`num absolute top-1/2 -translate-y-1/2 pl-2 text-sm whitespace-nowrap transition-opacity duration-300 ${hit ? "text-red-ink" : ""}`}
                  style={{ left: `${pos(r.hi)}%`, opacity: seen ? 1 : 0, transitionDelay: `${500 + i * 60}ms` }}
                >
                  {r.value.toFixed(3)}
                  <Ph />
                </span>
              </span>
            </li>
          );
        })}
      </ul>
      <div aria-hidden="true" className="mt-3 grid md:grid-cols-[19rem_1fr] md:gap-6">
        <span className="hidden md:block" />
        <span className="relative block h-5">
          {ticks.map((t) => (
            <span key={t} className="num absolute text-sm text-muted" style={{ left: `${pos(t)}%`, transform: t ? (t === max ? "translateX(-100%)" : "translateX(-50%)") : undefined }}>
              {t.toFixed(1)}
            </span>
          ))}
        </span>
      </div>
    </div>
  );
}

/** Figure 4: how the parts fit together, as two flows of text (no boxes; it reflows on a phone). */
export function Architecture({ seen }: { seen: boolean }) {
  const D = site.dataset;
  const flows = [
    {
      title: "Every upload",
      steps: [
        ["Website", "Next.js"],
        ["API", "FastAPI checks the file, saves a job"],
        ["Queue", "Redis"],
        ["Worker", "Celery, one video at a time: features, model, tips"],
        ["Jobs", "Postgres; the website polls until the result is there"],
      ],
    },
    {
      title: "Training, once",
      steps: [
        ["SnapUGC", `${D.labelled_videos.toLocaleString("en-US")} labels, ${D.videos_downloaded.toLocaleString("en-US")} videos`],
        ["Warehouse", "Spark, dbt, DuckDB"],
        ["Features", "hand-made video and audio, CLIP, MiniLM"],
        ["Model", "LightGBM with an 80% range; the worker loads it"],
      ],
    },
  ];
  return (
    <div className="grid gap-8 md:grid-cols-2">
      {flows.map((f, fi) => (
        <div key={f.title}>
          <p className="text-sm font-medium">{f.title}</p>
          <ol className="mt-3 border-l border-line">
            {f.steps.map(([name, sub], i) => (
              <li
                key={name}
                className="relative py-2 pl-5 transition-opacity duration-300"
                style={{ opacity: seen ? 1 : 0, transitionDelay: `${fi * 200 + i * 90}ms` }}
              >
                <span className="absolute top-[1.05rem] -left-[4px] h-[7px] w-[7px] rounded-full bg-fg" aria-hidden="true" />
                <span className="font-medium">{name}</span> <span className="text-muted">· {sub}</span>
              </li>
            ))}
          </ol>
        </div>
      ))}
    </div>
  );
}

/* Ready-made numbered figures with their captions, so the (server-rendered) article just places them. */

export function DeadLinksFigure({ n }: { n: number }) {
  const D = site.dataset;
  return (
    <Figure
      n={n}
      wide={false}
      caption={
        <>
          Share of dead Snapchat download links in each hook decile. {D.links_tested} links tested, 20 per decile, so a
          single decile is noisy; the trend is the point.
          <Ph />
        </>
      }
    >
      {(seen) => <DeadLinks seen={seen} />}
    </Figure>
  );
}

export function ModelWindowFigure({ n }: { n: number }) {
  return (
    <Figure
      n={n}
      caption={
        <>
          What the model reads from the first 5 seconds of a 10-second video. The tinted part is the first{" "}
          {site.model.hook_seconds} seconds, where most of the hand-made features are measured. Frame times are in
          seconds; the other frames fall later in the video.
        </>
      }
    >
      {(seen) => <ModelWindow seen={seen} />}
    </Figure>
  );
}

export function AblationFigure({ n }: { n: number }) {
  return (
    <Figure
      n={n}
      caption={
        <>
          Each row adds one kind of input. Bars: Spearman on the {site.final.n.val} validation videos, where every choice
          was made, with 95% intervals; where two intervals overlap, the difference may be luck. Under each label: the
          same model on the test set. Higher is better. Row {site.final.choice} is what the app uses.
          <Ph />
        </>
      }
    >
      {(seen) => <Ablation seen={seen} />}
    </Figure>
  );
}

export function ArchitectureFigure({ n }: { n: number }) {
  return (
    <Figure n={n} caption="How the parts fit together: what happens on every upload, and what was done once to train the model.">
      {(seen) => <Architecture seen={seen} />}
    </Figure>
  );
}
