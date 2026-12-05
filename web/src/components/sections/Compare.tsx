"use client";

import { AnimatePresence, motion } from "motion/react";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";

import LazyCanvas from "@/components/three/LazyCanvas";
import LitePhone from "@/components/ui/LitePhone";
import Dropzone from "@/components/ui/Dropzone";
import { BigNumber, RangeBar } from "@/components/ui/ResultView";
import SectionIntro from "@/components/ui/SectionIntro";
import { ApiError, compare, type CompareResult, type JobStatus, waitForJob } from "@/lib/api";
import { compareHeadline } from "@/lib/compare";
import { useReducedMotion } from "@/lib/hooks";
import { useObjectUrl } from "@/lib/useObjectUrl";

const StageScene = dynamic(() => import("@/components/three/StageScene"), { ssr: false });

type Phase = "idle" | "uploading" | JobStatus;

export default function Compare() {
  const [a, setA] = useState<File | null>(null);
  const [b, setB] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CompareResult | null>(null);
  const abort = useRef<AbortController | null>(null);
  const urlA = useObjectUrl(a);
  const urlB = useObjectUrl(b);
  const reduced = useReducedMotion();
  const busy = phase === "uploading" || phase === "queued" || phase === "running";
  const c = result?.comparison;

  useEffect(() => () => abort.current?.abort(), []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!a || !b || busy) return;
    setError(null);
    setResult(null);
    setPhase("uploading");
    abort.current = new AbortController();
    try {
      const { job_id } = await compare(a, b);
      setPhase("queued");
      setResult(await waitForJob<CompareResult>(job_id, setPhase, { signal: abort.current.signal }));
      setPhase("done");
    } catch (err) {
      setPhase("failed");
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
    }
  }

  const reset = (setter: (f: File | null) => void) => (f: File | null, err: string | null) => {
    setter(f);
    setError(err);
    setResult(null);
    setPhase("idle");
  };

  const lift = (side: "a" | "b") => (c && c.winner === side ? 1 : 0);
  const glow = (side: "a" | "b") => (c ? (c.winner === side ? 1 : c.too_close ? 0.25 : 0) : 0);

  return (
    <section id="compare" className="relative border-t border-line py-28 md:py-40" aria-labelledby="compare-title">
      <SectionIntro index="05" label="Compare" id="compare-title" title={<>Two edits.<br />One opening wins.</>}>
        <p>
          Cut the same video two ways and see which opening the model prefers. When the difference is within its
          uncertainty, it says so.
        </p>
      </SectionIntro>

      <form onSubmit={submit} className="mx-auto mt-16 max-w-[1400px] px-6 md:px-10">
        {/* The verdict sits ABOVE the stage, never on top of the phones. */}
        <AnimatePresence>
          {c && (
            <motion.p
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="display mb-6 text-center text-[clamp(2rem,4.5vw,4rem)]"
              aria-live="polite"
            >
              {compareHeadline(c)}
            </motion.p>
          )}
        </AnimatePresence>
        <div className="relative h-[380px] md:h-[520px]">
          <LazyCanvas
            className="absolute inset-0"
            camera={{ position: [0, 0.15, 5.6], fov: 35 }}
            fallback={
              <div className="flex h-full items-center justify-center gap-6 py-10">
                <LitePhone video={urlA} scan={busy} lift={lift("a")} glow={glow("a")} />
                <LitePhone video={urlB} scan={busy} lift={lift("b")} glow={glow("b")} />
              </div>
            }
          >
            <StageScene
              reduced={reduced}
              phones={[
                { video: urlA, scan: busy, lift: lift("a"), glow: glow("a") },
                { video: urlB, scan: busy, lift: lift("b"), glow: glow("b") },
              ]}
            />
          </LazyCanvas>
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-2">
          {(["a", "b"] as const).map((side) => {
            const r = result?.[side];
            return (
              <div key={side} className="space-y-6">
                <Dropzone id={`compare-${side}`} label={`Edit ${side.toUpperCase()}`} file={side === "a" ? a : b} onFile={reset(side === "a" ? setA : setB)} disabled={busy} compact />
                {r && (
                  <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className={`rounded-2xl border p-6 ${c?.winner === side ? "border-accent" : "border-line"}`}>
                    <div className="flex items-end justify-between gap-4">
                      <BigNumber value={r.hook_percentile} className="text-[clamp(4rem,8vw,7rem)]" />
                      <p className="label text-right">hook percentile</p>
                    </div>
                    <div className="mt-6">
                      <RangeBar low={r.range.low} high={r.range.high} point={r.hook_percentile} />
                    </div>
                  </motion.div>
                )}
              </div>
            );
          })}
        </div>

        <div className="mt-10 flex flex-wrap items-center gap-5">
          <button type="submit" className="btn btn-accent" disabled={!a || !b || busy}>
            {busy ? "Comparing…" : "Compare the two edits"}
          </button>
          <p className="label" role="status" aria-live="polite">
            {busy && <span className="mr-2 inline-block h-2 w-2 animate-pulse rounded-full bg-accent" />}
            {phase === "uploading" ? "Uploading both edits…" : busy ? "Scanning both openings…" : ""}
          </p>
        </div>
        {error && (
          <p role="alert" className="mt-6 rounded-xl border border-warn/50 bg-warn/10 p-4 text-lg">
            {error}
          </p>
        )}

        {c && (
          <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} className="mt-14 grid gap-8 border-t border-line pt-10 md:grid-cols-12" aria-live="polite">
            <p className="text-2xl leading-snug md:col-span-6 md:text-3xl">{c.verdict}</p>
            <div className="md:col-span-6">
              <p className="label mb-4">Why</p>
              {c.why.length ? (
                <ul className="space-y-3 text-lg">
                  {c.why.map((w) => (
                    <li key={w} className="border-l-2 border-accent pl-4">
                      {w}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-lg text-muted">No single reason stands out: the two openings look alike to the model.</p>
              )}
            </div>
          </motion.div>
        )}
      </form>
    </section>
  );
}
