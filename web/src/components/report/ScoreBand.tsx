"use client";

import type { AnalyzeResult } from "@/lib/api";
import { useCountUp } from "@/lib/playback";

/**
 * a) The score in words, and the 80% range drawn as a band on a 0-100 axis. The band is the honest part:
 * a wide band means the model is unsure, and the sentence under it says so.
 */
export default function ScoreBand({ result, animate = true }: { result: AnalyzeResult; animate?: boolean }) {
  const shown = useCountUp(result.hook_percentile, animate);
  const { low, high, level } = result.range;
  const width = high - low;
  return (
    <section aria-labelledby="score-title">
      <h2 id="score-title" className="text-sm text-muted">
        Hook score
      </h2>
      <p className="heading mt-1 text-xl md:text-2xl">
        Better than about <span className="num">{shown}%</span> of videos in the dataset
      </p>

      <div className="mt-5 max-w-xl" aria-hidden="true">
        <div className="relative h-8">
          <span className="absolute top-1/2 h-px w-full bg-line" />
          <span
            className="absolute top-1/2 h-2 -translate-y-1/2 rounded-[2px] bg-fg/25"
            style={{ left: `${low}%`, width: `${width}%` }}
          />
          <span className="absolute top-0 h-full w-0.5 -translate-x-1/2 bg-red" style={{ left: `${result.hook_percentile}%` }} />
        </div>
        <div className="num flex justify-between text-[12px] text-muted">
          <span>0</span>
          <span>50</span>
          <span>100</span>
        </div>
      </div>
      <p className="mt-2 text-sm text-muted">
        {level}% range: <span className="num text-fg">{low}</span> to <span className="num text-fg">{high}</span>.{" "}
        {width >= 60
          ? "A wide range: the model is unsure about this video."
          : width >= 35
            ? "For about 8 in 10 videos, the true score lands inside a range like this."
            : "A narrow range: the model is fairly sure."}
      </p>
    </section>
  );
}
