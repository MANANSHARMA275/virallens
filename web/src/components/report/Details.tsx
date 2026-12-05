import type { AnalyzeResult } from "@/lib/api";
import { timecode } from "@/lib/media";
import { reasonMoment, tipReason } from "@/lib/moments";
import { site } from "@/lib/site";

/** d) Tips, each linked to the reason it was written from (and its moment, when it has one). */
export function TipList({ result, onSeek }: { result: AnalyzeResult; onSeek?: (t: number) => void }) {
  const tips = result.tips?.tips ?? [];
  if (tips.length === 0) return null;
  return (
    <section aria-labelledby="tips-title">
      <h2 id="tips-title" className="text-lg font-medium">
        Things to try
      </h2>
      <ol className="mt-3 space-y-3">
        {tips.map((tip, i) => {
          const r = result.reasons[tipReason(tip, result.reasons)];
          const m = r ? reasonMoment(r, result.video) : null;
          const at = m ? (m.kind === "at" ? m.t : m.from) : null;
          return (
            <li key={i} className="grid grid-cols-[1.5rem_1fr] gap-x-2">
              <span className="num text-sm leading-6 text-muted">{i + 1}.</span>
              <div>
                <p>{tip}</p>
                {r && (
                  <p className="mt-0.5 text-sm text-muted">
                    From: {r.label}
                    {m && at != null && onSeek && (
                      <>
                        {" · "}
                        <button type="button" className="num text-red-ink hover:underline" onClick={() => onSeek(at)}>
                          {m.kind === "at" ? timecode(m.t) : `${timecode(m.from)}–${timecode(m.to)}`}
                        </button>
                      </>
                    )}
                  </p>
                )}
              </div>
            </li>
          );
        })}
      </ol>
      {result.tips?.source && (
        <p className="mt-3 text-sm text-muted">
          {result.tips.source === "template" ? "Written by fixed rules from the numbers above." : "Rephrased by a small local language model; every number was checked against the analysis."}
        </p>
      )}
    </section>
  );
}

/** e) Videos in the dataset that look most like this one: statistics only, never their frames or text. */
export function SimilarTable({ result }: { result: AnalyzeResult }) {
  if (result.similar.length === 0) return null;
  return (
    <section aria-labelledby="similar-title">
      <h2 id="similar-title" className="text-lg font-medium">
        Similar videos in the dataset
      </h2>
      <p className="mt-1 text-sm text-muted">The closest matches by what they look like. Only their numbers are shown.</p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[520px] text-left text-sm">
          <thead className="text-muted">
            <tr className="border-b border-line">
              <th className="py-2 pr-4 font-normal">Similarity</th>
              <th className="py-2 pr-4 font-normal">Their hook score</th>
              <th className="py-2 pr-4 font-normal">Length</th>
              <th className="py-2 pr-4 font-normal">Cuts in the first 3 s</th>
              <th className="py-2 font-normal">Sound</th>
            </tr>
          </thead>
          <tbody className="num">
            {result.similar.map((s, i) => (
              <tr key={i} className="border-b border-line last:border-0">
                <td className="py-2 pr-4">{Math.round(s.similarity * 100)}%</td>
                <td className="py-2 pr-4">
                  <span className="inline-flex items-center gap-2">
                    <span className="relative inline-block h-1.5 w-16 bg-line" aria-hidden="true">
                      <span className="absolute inset-y-0 left-0 bg-fg/60" style={{ width: `${s.hook_score}%` }} />
                    </span>
                    {s.hook_score}
                  </span>
                </td>
                <td className="py-2 pr-4">{s.duration_s.toFixed(1)} s</td>
                <td className="py-2 pr-4">{s.cuts_first3s}</td>
                <td className="py-2 font-sans">{s.has_audio ? "yes" : "no"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** f) The small print: which model, how good it is on unseen videos, and what happens to the upload. */
export function SmallPrint({ result }: { result: AnalyzeResult }) {
  const [lo, hi] = result.model.test_srocc_ci;
  return (
    <section aria-label="About this result" className="space-y-1 border-t border-line pt-4 text-sm text-muted">
      <p>
        Model: {result.model.name}. On {site.final.n.test} unseen test videos it ranks videos with a Spearman correlation of{" "}
        <span className="num">{result.model.test_srocc.toFixed(3)}</span> (95% CI <span className="num">{lo.toFixed(2)}</span>–
        <span className="num">{hi.toFixed(2)}</span>); its 80% ranges held the true score for{" "}
        <span className="num">{Math.round(result.model.range_coverage * 100)}%</span> of them.
      </p>
      <p>{result.disclaimer}</p>
      <p>Your video is deleted after processing. Analyzed in <span className="num">{result.seconds.toFixed(1)}</span> s.</p>
    </section>
  );
}
