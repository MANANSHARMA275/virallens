"use client";

import { useEffect, useRef, useState } from "react";

import ClipReport from "@/components/report/ClipReport";
import Timeline from "@/components/timeline/Timeline";
import { analyze, ApiError, checkFile, waitForJob, type AnalyzeResult, type JobStatus } from "@/lib/api";
import { useClip } from "@/lib/useClip";

/** Seconds since `since`, ticking once a second (null: not running). */
export function useElapsed(since: number | null): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (since == null) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [since]);
  return since == null ? 0 : Math.max(0, Math.round((now - since) / 1000));
}

export const STATUS_TEXT: Record<JobStatus | "uploading", string> = {
  uploading: "Uploading",
  queued: "Waiting for a free worker",
  running: "Analyzing",
  done: "Done",
  failed: "Failed",
};

/** A file picker as a plain text button (the hidden input does the work). */
export function FilePick({
  id,
  label,
  file,
  onFile,
  disabled,
}: {
  id: string;
  label: string; // the hidden input's name for screen readers (the visible button opens it)
  file: File | null;
  onFile: (f: File) => void;
  disabled?: boolean;
}) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <div>
      <input
        ref={input}
        id={id}
        aria-label={label}
        type="file"
        accept="video/mp4,video/quicktime,.mp4,.mov"
        className="sr-only"
        disabled={disabled}
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onFile(f);
          e.target.value = ""; // choosing the same file again still triggers a change
        }}
      />
      <button type="button" className="link text-left" disabled={disabled} onClick={() => input.current?.click()}>
        {file ? "Choose a different video" : "Choose a video"}
      </button>
      {file && (
        <p className="mt-1 truncate text-sm text-muted" title={file.name}>
          {file.name} · <span className="num">{(file.size / 1024 / 1024).toFixed(1)}</span> MB
        </p>
      )}
    </div>
  );
}

/** Drag a video onto `children` (the empty timeline is the drop target). */
export function DropArea({ onFile, children, label }: { onFile: (f: File) => void; children: React.ReactNode; label: string }) {
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const f = e.dataTransfer.files?.[0];
        if (f) onFile(f);
      }}
      className={`rounded-[4px] transition-[outline-color] duration-200 outline-2 outline-offset-4 ${over ? "outline-red" : "outline-transparent"}`}
    >
      <input
        ref={input}
        type="file"
        tabIndex={-1}
        aria-hidden="true"
        accept="video/mp4,video/quicktime,.mp4,.mov"
        className="sr-only"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onFile(f);
          e.target.value = "";
        }}
      />
      <button type="button" className="block w-full text-left" onClick={() => input.current?.click()} aria-label={label}>
        {children}
      </button>
    </div>
  );
}

export default function AnalyzeTool() {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState<JobStatus | "uploading" | null>(null);
  const [since, setSince] = useState<number | null>(null);
  const [result, setResult] = useState<AnalyzeResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const clip = useClip(file);
  const elapsed = useElapsed(since);
  const busy = status === "uploading" || status === "queued" || status === "running";

  const choose = (f: File) => {
    const problem = checkFile(f);
    setError(problem);
    if (problem) return;
    setFile(f);
    setResult(null);
    setStatus(null);
  };

  // The browser knows the length as soon as it has read the file: warn early (the API checks again).
  const d = clip.strip?.duration;
  const lengthProblem = d != null && (d < 5 || d > 90) ? `This video is ${d.toFixed(1)} s long; videos must be 5 to 90 seconds.` : null;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file || busy) return;
    setError(null);
    setResult(null);
    setStatus("uploading");
    setSince(Date.now());
    try {
      const { job_id } = await analyze(file, title.trim() || undefined, description.trim() || undefined);
      setStatus("queued");
      setResult(await waitForJob<AnalyzeResult>(job_id, setStatus));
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
      <form onSubmit={submit} className="space-y-6 md:col-span-4 lg:col-span-3 md:border-r md:border-line md:pr-8">
        <div>
          <h1 className="heading text-xl">Analyze a video</h1>
          <p className="mt-2 text-sm text-muted">An .mp4 or .mov, 5 to 90 seconds, up to 100 MB.</p>
        </div>

        <div>
          <p className="mb-1 text-sm text-muted" id="video-label">
            Video
          </p>
          <FilePick id="analyze-file" label="Video file" file={file} onFile={choose} disabled={busy} />
        </div>

        <label className="block">
          <span className="mb-1 block text-sm text-muted">Title (optional)</span>
          <input className="field" value={title} maxLength={300} onChange={(e) => setTitle(e.target.value)} placeholder="What you'd post it as" disabled={busy} />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm text-muted">Description (optional)</span>
          <textarea
            className="field min-h-20 resize-y"
            value={description}
            maxLength={3000}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Caption, #hashtags"
            disabled={busy}
          />
        </label>

        <div className="space-y-3">
          <button type="submit" className="btn-primary" disabled={!file || busy || Boolean(lengthProblem)}>
            {busy ? "Analyzing…" : "Analyze"}
          </button>
          {busy && status && (
            <p className="text-sm text-muted" aria-live="polite">
              {STATUS_TEXT[status]}… <span className="num">{elapsed}</span> s
            </p>
          )}
          {(error || lengthProblem) && (
            <p role="alert" className="text-sm text-hurts">
              {error ?? lengthProblem}
            </p>
          )}
        </div>

        <p className="text-sm text-muted">
          Your video is used only for this analysis and deleted straight after. The score compares your opening with
          Snapchat Spotlight videos; it is a research demo, not a guarantee, and not a score for other platforms.
        </p>
      </form>

      <div className="min-w-0 md:col-span-8 lg:col-span-9">
        {file ? (
          <ClipReport
            clip={clip}
            result={result}
            name={file.name}
            status={
              <div className="space-y-1">
                <p className="text-sm text-muted">Hook score</p>
                <p className="heading text-xl text-muted">
                  {busy ? "Working on it…" : "Not analyzed yet"}
                </p>
                <p className="text-sm text-muted">
                  {busy ? "This usually takes 10 to 40 seconds." : "Add a title if you have one, then press Analyze."}
                </p>
              </div>
            }
          />
        ) : (
          <div className="space-y-3">
            <p className="text-sm text-muted">The report appears here: score, timeline, and what moved the score.</p>
            <DropArea onFile={choose} label="Choose a video, or drop one here">
              <Timeline
                label="Empty timeline"
                strip={null}
                wave={null}
                empty={
                  <span className="rounded-[4px] bg-bg/85 px-3 py-2 text-fg">
                    Your first 5 seconds will appear here. Drop a video, or click to choose one.
                  </span>
                }
              />
            </DropArea>
          </div>
        )}
      </div>
    </div>
  );
}
