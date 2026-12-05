"use client";

import { useEffect, useRef } from "react";

import Counter from "@/components/ui/Counter";
import SectionIntro from "@/components/ui/SectionIntro";
import { Ph } from "@/components/ui/Placeholder";
import { PLACEHOLDER, site } from "@/lib/site";
import { onGsap } from "@/lib/gsap";
import { useIsMobile, useReducedMotion } from "@/lib/hooks";

const D = site.dataset;
const W = 1000;
const H = 420;
const PAD = { l: 90, r: 20, t: 30, b: 60 }; // l: room for "100%" at the larger mobile text size
const x = (i: number) => PAD.l + ((W - PAD.l - PAD.r) / 10) * (i + 0.5);
const y = (v: number) => PAD.t + (H - PAD.t - PAD.b) * (1 - v);

export default function DataStory() {
  const ref = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();
  // The SVG scales with the screen, so on a phone 14-unit text would be ~5 px: double it there.
  const fs = useIsMobile() ? 2.1 : 1;

  useEffect(() => {
    if (reduced) return;
    return onGsap(({ gsap }) => {
      const ctx = gsap.context(() => {
        // Plays once when the chart comes into view (not tied to scroll position), so the chart is never
        // left half-drawn on screen, like the ablation chart in Results.
        const st = { trigger: ".dead-chart", start: "top 75%" };
        gsap.from(".dead-bar", { scaleY: 0, transformOrigin: "50% 100%", stagger: 0.08, duration: 1.2, ease: "expo.out", scrollTrigger: st });
        gsap.from(".dead-value", { opacity: 0, stagger: 0.08, delay: 0.5, duration: 0.6, scrollTrigger: st });
      }, ref);
      return () => ctx.revert();
    });
  }, [reduced]);

  const stats = [
    { value: D.labelled_videos, label: "labelled short videos (SnapUGC)", decimals: 0, suffix: "" },
    { value: D.dead_share * 100, label: "of Snapchat download links were dead", decimals: 1, suffix: "%" },
    { value: D.per_decile, label: `videos per hook decile: ${D.videos_downloaded.toLocaleString("en-US")} downloaded`, decimals: 0, suffix: "" },
  ];

  return (
    <section ref={ref} id="data" className="relative border-t border-line py-28 md:py-40" aria-labelledby="data-title">
      <SectionIntro index="03" label="The data" id="data-title" title={<>The links that died<br />were the good ones</>}>
        <p>
          Each video comes with a hook score from real Snapchat viewers: how likely they were to watch past the
          first 5 seconds, as a rank among the dataset&apos;s videos. But when we tested{" "}
          {D.links_tested}
          <Ph /> download links, most were dead, and the stronger the hook, the more likely the link had
          died.
        </p>
      </SectionIntro>

      <div className="mx-auto mt-20 grid max-w-[1400px] gap-px border-y border-line bg-line px-0 md:grid-cols-3">
        {stats.map((s) => (
          <div key={s.label} className="bg-ink px-6 py-10 md:px-10">
            <Counter placeholder value={s.value} decimals={s.decimals} suffix={s.suffix} className="display block text-[clamp(3.5rem,7vw,6.5rem)] text-accent" />
            <p className="label mt-4">{s.label}</p>
          </div>
        ))}
      </div>

      <div className="mx-auto mt-20 grid max-w-[1400px] gap-10 px-6 md:grid-cols-12 md:px-10">
        <figure className="dead-chart md:col-span-8">
          <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-labelledby="dead-title dead-desc">
            <title id="dead-title">Share of dead download links by hook decile</title>
            <desc id="dead-desc">
              {D.dead_by_decile.map((v, i) => `decile ${i + 1}: ${Math.round(v * 100)}% dead`).join("; ")}
            </desc>
            {[0, 0.25, 0.5, 0.75, 1].map((v) => (
              <g key={v}>
                <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} stroke="rgb(236 233 226 / 0.1)" />
                <text x={PAD.l - 12} y={y(v) + 5} textAnchor="end" fill="#9a9a93" fontSize={14 * fs} fontFamily="var(--font-mono)">
                  {v * 100}%
                </text>
              </g>
            ))}
            {D.dead_by_decile.map((v, i) => (
              <rect key={i} className="dead-bar" x={x(i) - 26} y={y(v)} width="52" height={y(0) - y(v)} fill="#d4ff3a" fillOpacity={0.12 + v * 0.35} />
            ))}
            {/* Each bar says its own value (the earlier yellow line repeated the bars without a label). */}
            {D.dead_by_decile.map((v, i) => (
              <g key={i}>
                <text
                  className="dead-value"
                  x={x(i)}
                  y={y(v) - 10}
                  textAnchor="middle"
                  fill="#ece9e2"
                  fontSize={(fs === 1 ? 15 : 13) * fs}
                  fontFamily="var(--font-mono)"
                >
                  {Math.round(v * 100)}%
                </text>
                <text x={x(i)} y={H - PAD.b + 28} textAnchor="middle" fill="#9a9a93" fontSize={14 * fs} fontFamily="var(--font-mono)">
                  {i + 1}
                </text>
              </g>
            ))}
            {PLACEHOLDER && (
              <text x={W - PAD.r} y={PAD.t - 8} textAnchor="end" fill="#ff5c39" fontSize={14 * fs} fontFamily="var(--font-mono)">
                PLACEHOLDER DATA
              </text>
            )}
            {fs === 1 && ( // on a phone it would collide with the 1-10 labels; the caption below says the same
              <text x={W - PAD.r} y={H - 6} textAnchor="end" fill="#9a9a93" fontSize={13} fontFamily="var(--font-mono)">
                HOOK DECILE (1 = WEAKEST, 10 = STRONGEST) →
              </text>
            )}
          </svg>
          <figcaption className="label mt-4">
            Dead links by hook decile (1 = weakest, 10 = strongest), {D.links_tested} links tested (20 per decile; single deciles are noisy)
            <Ph />
          </figcaption>
        </figure>
        <div className="flex flex-col justify-end gap-6 md:col-span-4">
          <p className="text-xl leading-snug text-paper/85">
            Links that still worked averaged a hook score of{" "}
            <span className="num text-paper">{D.alive_mean_ecr.toFixed(3)}</span>
            <Ph />; dead ones{" "}
            <span className="num text-paper">{D.dead_mean_ecr.toFixed(3)}</span>
            <Ph />. Training only on survivors would
            have taught the model that strong hooks barely exist.
          </p>
          <p className="border-l-2 border-accent pl-5 text-xl leading-snug">
            So we used a public mirror of the dataset, which has every video, and sampled {D.per_decile}
            <Ph /> from each
            decile: weak and strong hooks equally represented.
          </p>
        </div>
      </div>
    </section>
  );
}
