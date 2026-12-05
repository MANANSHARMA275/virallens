"use client";

import { AnimatePresence, motion } from "motion/react";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";

import LazyCanvas from "@/components/three/LazyCanvas";
import LitePhone from "@/components/ui/LitePhone";
import Dropzone from "@/components/ui/Dropzone";
import ResultView from "@/components/ui/ResultView";
import SectionIntro from "@/components/ui/SectionIntro";
import { type AnalyzeResult, analyze, ApiError, type JobStatus, waitForJob } from "@/lib/api";
import { useObjectUrl } from "@/lib/useObjectUrl";
import { useReducedMotion } from "@/lib/hooks";

const StageScene = dynamic(() => import("@/components/three/StageScene"), { ssr: false });

type Phase = "idle" | "uploading" | JobStatus;
const STATUS_TEXT: Record<Phase, string> = {
  idle: "",
  uploading: "Uploading your video…",
  queued: "In the queue…",
  running: "Scanning frames, sound and text…",
  done: "Done.",
  failed: "",
};

export default function Analyze() {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResult | null>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  const abort = useRef<AbortController | null>(null);
  const video = useObjectUrl(file);
  const reduced = useReducedMotion();
  const busy = phase === "uploading" || phase === "queued" || phase === "running";

  useEffect(() => () => abort.current?.abort(), []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file || busy) return;
    setError(null);
    setResult(null);
    setPhase("uploading");
    abort.current = new AbortController();
    try {
      const { job_id } = await analyze(file, title.trim(), description.trim());
      setPhase("queued");
      const r = await waitForJob<AnalyzeResult>(job_id, setPhase, { signal: abort.current.signal });
      setResult(r);
      setPhase("done");
      requestAnimationFrame(() => resultRef.current?.focus());
    } catch (err) {
      setPhase("failed");
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
    }
  }

  return (
    <section id="analyze" className="relative border-t border-line py-28 md:py-40" aria-labelledby="analyze-title">
      <SectionIntro index="04" label="Analyze" id="analyze-title" title={<>Score <span className="text-accent">your</span> hook</>}>
        <p>Upload a short video. We look at its opening the way the model learned to, and tell you where it stands.</p>
      </SectionIntro>

      <div className="mx-auto mt-16 grid max-w-[1400px] gap-10 px-6 md:grid-cols-12 md:px-10">
        <form onSubmit={submit} className="space-y-8 md:col-span-6" aria-describedby="analyze-rules">
          <Dropzone
            id="analyze-file"
            label="Your video"
            file={file}
            disabled={busy}
            onFile={(f, err) => {
              setFile(f);
              setError(err);
              setResult(null);
              setPhase("idle");
            }}
          />
          <p id="analyze-rules" className="sr-only">
            Accepted: mp4 or mov, up to 100 megabytes, between 5 and 90 seconds long.
          </p>
          <div className="grid gap-6 sm:grid-cols-2">
            <label className="block">
              <span className="label">Title (optional)</span>
              <input className="field" value={title} maxLength={300} onChange={(e) => setTitle(e.target.value)} placeholder="What you'd post it as" disabled={busy} />
            </label>
            <label className="block">
              <span className="label">Description (optional)</span>
              <input className="field" value={description} maxLength={3000} onChange={(e) => setDescription(e.target.value)} placeholder="Caption, #hashtags" disabled={busy} />
            </label>
          </div>
          <div className="flex flex-wrap items-center gap-5">
            <button type="submit" className="btn btn-accent" disabled={!file || busy}>
              {busy ? "Analysing…" : "Score my hook"}
            </button>
            <p className="label" role="status" aria-live="polite">
              {busy && <span className="mr-2 inline-block h-2 w-2 animate-pulse rounded-full bg-accent" />}
              {STATUS_TEXT[phase]}
            </p>
          </div>
          {error && (
            <p role="alert" className="rounded-xl border border-warn/50 bg-warn/10 p-4 text-lg">
              {error}
            </p>
          )}
          <p className="text-sm text-muted">
            Your video is used only for this analysis and deleted straight after. The score compares your hook with
            Snapchat Spotlight videos; it is a research demo, not a guarantee, and not a score for any other platform.
          </p>
        </form>

        <div className="relative h-[440px] md:col-span-6 md:h-[560px]">
          <div className="halftone absolute inset-0 rounded-3xl opacity-40" />
          <LazyCanvas
            className="absolute inset-0"
            camera={{ position: [0, 0, 5.2], fov: 35 }}
            fallback={
              <div className="flex h-full items-center justify-center py-6">
                <LitePhone video={video} scan={busy} glow={phase === "done" ? 0.6 : 0} />
              </div>
            }
          >
            <StageScene reduced={reduced} phones={[{ video, scan: busy, lift: 0, glow: phase === "done" ? 0.6 : 0 }]} />
          </LazyCanvas>
          {!file && (
            <p className="label pointer-events-none absolute inset-x-0 bottom-4 text-center">Your video will play here</p>
          )}
        </div>
      </div>

      <AnimatePresence>
        {result && (
          <motion.div
            ref={resultRef}
            tabIndex={-1}
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
            className="mx-auto mt-24 max-w-[1400px] px-6 outline-none md:px-10"
          >
            <ResultView result={result} />
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
