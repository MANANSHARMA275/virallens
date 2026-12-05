/**
 * The ONE place the website talks to the ViralLens API. Every request and response type lives here,
 * mirroring the Pydantic models in src/virallens/serving/schemas.py.
 *
 * Flow: POST a video -> get a job_id -> poll GET /jobs/{id} until "done" or "failed".
 * The API base URL comes from NEXT_PUBLIC_API_URL (set at build time), default http://localhost:8000.
 */

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

// ---- types (keep in step with schemas.py) ---------------------------------------------------
export type JobStatus = "queued" | "running" | "done" | "failed";

export interface Range {
  low: number;
  high: number;
  level: number;
}
export interface Reason {
  feature: string;
  label: string;
  value: string | null;
  effect_points: number;
  direction: "up" | "down";
  text: string;
}
export interface SimilarVideo {
  similarity: number;
  hook_score: number; // that video's real hook score, 0-100
  hook_decile: number;
  duration_s: number;
  cuts_first3s: number;
  has_audio: number;
}
export interface VideoStats {
  duration_s: number | null;
  has_audio: number;
  cuts_first3s: number;
  seconds_to_first_cut: number | null;
  loudness_db_first3s: number | null;
  silence_share_first3s: number | null;
  is_vertical: number;
  has_title: number;
  has_description: number;
}
export interface Tips {
  tips: string[];
  source: string;
}
export interface AnalyzeResult {
  hook_percentile: number;
  headline: string;
  range: Range;
  reasons: Reason[];
  similar: SimilarVideo[];
  video: VideoStats;
  model: { name: string; test_srocc: number; test_srocc_ci: number[]; range_coverage: number };
  warnings: string[];
  disclaimer: string;
  seconds: number;
  tips: Tips | null;
}
export interface Comparison {
  winner: "a" | "b" | null;
  too_close: boolean;
  difference_points: number;
  range_overlap: number;
  threshold_points: number; // differences below this are "too close to call" (measured on val pairs)
  verdict: string;
  why: string[];
}
export interface CompareResult {
  a: AnalyzeResult;
  b: AnalyzeResult;
  comparison: Comparison;
}
export interface Job<R> {
  job_id: string;
  type: "analyze" | "compare";
  status: JobStatus;
  created_at: string;
  finished_at: string | null;
  result: R | null;
  error: string | null;
}

// ---- client-side checks (the API checks again; these just give instant feedback) --------------
export const MAX_MB = 100;
export function checkFile(file: File): string | null {
  const ok = /\.(mp4|mov)$/i.test(file.name);
  if (!ok) return "Please choose an .mp4 or .mov video.";
  if (file.size > MAX_MB * 1024 * 1024) return `That video is larger than ${MAX_MB} MB.`;
  return null;
}

// ---- requests -------------------------------------------------------------------------------
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function send<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError(0, "Can't reach the ViralLens API. Is it running?");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : "Something went wrong. Please try again.";
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export function analyze(video: File, title?: string, description?: string) {
  const form = new FormData();
  form.append("video", video);
  if (title) form.append("title", title);
  if (description) form.append("description", description);
  return send<{ job_id: string }>("/analyze", { method: "POST", body: form });
}

export function compare(a: File, b: File) {
  const form = new FormData();
  form.append("video_a", a);
  form.append("video_b", b);
  return send<{ job_id: string }>("/compare", { method: "POST", body: form });
}

export function getJob<R>(id: string) {
  return send<Job<R>>(`/jobs/${encodeURIComponent(id)}`);
}

/** Poll a job every `everyMs` until it finishes; calls onStatus on each change. */
export async function waitForJob<R>(
  id: string,
  onStatus?: (s: JobStatus) => void,
  { everyMs = 1500, timeoutMs = 5 * 60_000, signal }: { everyMs?: number; timeoutMs?: number; signal?: AbortSignal } = {},
): Promise<R> {
  const start = Date.now();
  let last: JobStatus | null = null;
  while (Date.now() - start < timeoutMs) {
    if (signal?.aborted) throw new ApiError(0, "Cancelled.");
    const job = await getJob<R>(id);
    if (job.status !== last) onStatus?.((last = job.status));
    if (job.status === "done" && job.result) return job.result;
    if (job.status === "failed") throw new ApiError(500, job.error ?? "The analysis failed.");
    await new Promise((r) => setTimeout(r, everyMs));
  }
  throw new ApiError(504, "This is taking too long. Please try again.");
}
