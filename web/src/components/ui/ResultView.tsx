"use client";

import { animate, motion, useMotionValue, useReducedMotion as useMotionReduced, useTransform } from "motion/react";
import { useEffect } from "react";

import { Ph } from "@/components/ui/Placeholder";
import type { AnalyzeResult, Reason } from "@/lib/api";

const rise = {
  hidden: { opacity: 0, y: 24 },
  show: (i: number) => ({ opacity: 1, y: 0, transition: { delay: 0.15 + i * 0.08, duration: 0.7, ease: [0.16, 1, 0.3, 1] as const } }),
};

/** The giant percentile: counts up from 0 once the result arrives. */
export function BigNumber({ value, className = "" }: { value: number; className?: string }) {
  const reduced = useMotionReduced();
  const mv = useMotionValue(reduced ? value : 0);
  const text = useTransform(mv, (v) => Math.round(v).toString());
  useEffect(() => {
    if (reduced) return mv.set(value);
    const c = animate(mv, value, { duration: 1.8, ease: [0.16, 1, 0.3, 1] });
    return () => c.stop();
  }, [value, reduced, mv]);
  return (
    <span className={`display inline-flex items-start leading-none ${className}`}>
      <motion.span className="num tracking-tighter" aria-hidden="true">
        {text}
      </motion.span>
      <span className="mt-[0.08em] text-[0.4em] text-accent" aria-hidden="true">
        %
      </span>
      <span className="sr-only">{value} percent</span>
      <Ph />
    </span>
  );
}

/** The 80% range on a 0-100 track, with the prediction marked. */
export function RangeBar({ low, high, point, label = true }: { low: number; high: number; point: number; label?: boolean }) {
  return (
    <div>
      <div className="relative h-3 rounded-full bg-paper/10" role="img" aria-label={`80% range: ${low} to ${high}; prediction ${point}`}>
        <motion.div
          className="absolute inset-y-0 rounded-full bg-accent/80"
          initial={{ left: `${point}%`, right: `${100 - point}%` }}
          animate={{ left: `${low}%`, right: `${100 - high}%` }}
          transition={{ duration: 1.2, delay: 0.4, ease: [0.16, 1, 0.3, 1] }}
        />
        <div className="absolute top-1/2 h-6 w-[3px] -translate-x-1/2 -translate-y-1/2 rounded bg-paper" style={{ left: `${point}%` }} />
      </div>
      {label && (
        <div className="num mt-3 flex justify-between text-sm text-muted">
          <span>0</span>
          <span className="text-paper">
            80% range: {low} to {high}
            <Ph />
          </span>
          <span>100</span>
        </div>
      )}
    </div>
  );
}

function ReasonCard({ r, i }: { r: Reason; i: number }) {
  const up = r.direction === "up";
  return (
    <motion.li variants={rise} initial="hidden" animate="show" custom={i} className="flex flex-col rounded-2xl border border-line bg-ink-2 p-5">
      {/* Number on its own row: side by side with the label, five narrow cards wrapped the label one word per line. */}
      <p className={`num text-2xl ${up ? "text-accent" : "text-warn"}`}>
        <span aria-hidden="true">{up ? "↑" : "↓"} </span>
        {up ? "+" : "−"}
        {Math.abs(r.effect_points).toFixed(1)}
        <Ph />
        <span className="sr-only">{up ? " points up" : " points down"}</span>
      </p>
      <p className="mt-3 text-lg leading-snug">{r.label}</p>
      {r.value && <p className="num mt-auto pt-4 text-sm text-muted">{r.value}</p>}
    </motion.li>
  );
}

export default function ResultView({ result }: { result: AnalyzeResult }) {
  const tipsBy = result.tips?.source.startsWith("llm:")
    ? `Written by a local language model (${result.tips.source.split("/").slice(1).join("/")}); every number checked against the analysis.`
    : "Rule-based tips built from your top reasons.";
  return (
    <div className="space-y-16" aria-live="polite">
      {result.warnings?.length > 0 && (
        <ul className="space-y-2">
          {result.warnings.map((w) => (
            <li key={w} role="note" className="rounded-xl border border-warn/50 bg-warn/10 p-4 text-lg">
              {w}
            </li>
          ))}
        </ul>
      )}
      <div className="grid gap-8 md:grid-cols-12 md:items-end">
        <div className="md:col-span-5">
          <p className="label">Hook percentile</p>
          <BigNumber value={result.hook_percentile} className="text-[clamp(7rem,16vw,14rem)]" />
        </div>
        <div className="md:col-span-7">
          <p className="text-2xl leading-snug md:text-3xl">{result.headline}</p>
          <div className="mt-8">
            <RangeBar low={result.range.low} high={result.range.high} point={result.hook_percentile} />
          </div>
          <p className="mt-3 text-sm text-muted">
            For about 8 in 10 videos, the true score lands inside a range like this. A wide range means the model is
            unsure.
          </p>
        </div>
      </div>

      <div>
        <p className="label mb-5">Top reasons (how much each pushed the score, in points)</p>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {result.reasons.map((r, i) => (
            <ReasonCard key={r.feature} r={r} i={i} />
          ))}
        </ul>
      </div>

      {result.tips && (
        <div className="grid gap-8 md:grid-cols-12">
          <div className="md:col-span-4">
            <p className="label">Three things to try</p>
            <p className="mt-3 text-sm text-muted">{tipsBy}</p>
          </div>
          <ol className="space-y-5 md:col-span-8">
            {result.tips.tips.map((t, i) => (
              <motion.li key={i} variants={rise} initial="hidden" animate="show" custom={i + 5} className="flex gap-5 border-t border-line pt-5 text-xl leading-snug">
                <span className="num text-accent">0{i + 1}</span>
                <span>{t}</span>
              </motion.li>
            ))}
          </ol>
        </div>
      )}

      <div>
        <p className="label mb-5">
          5 videos in our dataset that look most like yours (stats only) <Ph />
        </p>
        <div className="overflow-x-auto">
          <table className="num w-full min-w-[560px] text-left text-sm">
            <thead className="text-muted">
              <tr className="border-b border-line">
                <th className="py-3 font-normal">Look-alike</th>
                <th className="py-3 font-normal">Hook decile (1-10)</th>
                <th className="py-3 font-normal">Length</th>
                <th className="py-3 font-normal">Cuts in first 3 s</th>
                <th className="py-3 font-normal">Sound</th>
              </tr>
            </thead>
            <tbody>
              {result.similar.map((s, i) => (
                <tr key={i} className="border-b border-line">
                  <td className="py-3">
                    #{i + 1} <span className="text-muted">({Math.round(s.similarity * 100)}% similar)</span>
                  </td>
                  <td className="py-3">
                    <span className="inline-flex items-center gap-3">
                      <span className="flex gap-[3px]" aria-hidden="true">
                        {Array.from({ length: 10 }, (_, k) => (
                          <span key={k} className={`h-3 w-[6px] rounded-sm ${k < s.hook_decile ? "bg-accent" : "bg-paper/15"}`} />
                        ))}
                      </span>
                      {s.hook_decile}
                    </span>
                  </td>
                  <td className="py-3">{s.duration_s.toFixed(1)} s</td>
                  <td className="py-3">{s.cuts_first3s}</td>
                  <td className="py-3">{s.has_audio ? "yes" : "no"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <p className="max-w-3xl text-sm text-muted">
        <Ph /> {result.disclaimer} Model: {result.model.name}, test Spearman {result.model.test_srocc.toFixed(2)} [
        {result.model.test_srocc_ci[0].toFixed(2)}, {result.model.test_srocc_ci[1].toFixed(2)}]. Analysed in{" "}
        {result.seconds.toFixed(1)} s; your video was deleted after processing.
      </p>
    </div>
  );
}
