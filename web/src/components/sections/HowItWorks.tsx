"use client";

import { useEffect, useRef, useState } from "react";

import { ph, site } from "@/lib/site";
import { onGsap } from "@/lib/gsap";
import { useReducedMotion } from "@/lib/hooks";

const STEPS = [
  { title: "One video", text: "You upload an .mp4 or .mov, 5 to 90 seconds long." },
  {
    title: "Split into signals",
    text: "8 frames (4 of them from the first 3 seconds), the soundtrack, and your title and description.",
  },
  {
    title: "Into the model",
    text: `CLIP reads the pictures, hand-made features measure cuts, motion and loudness, MiniLM reads the text. LightGBM weighs them, trained on ${ph(site.final.n.train.toLocaleString("en-US"))} labelled videos.`,
  },
  { title: "A score, with honest error bars", text: "Your hook percentile, an 80% range, and the top reasons behind it." },
];

const WAVE = Array.from({ length: 48 }, (_, i) => {
  const x = 440 + i * 4.6;
  const amp = 8 + 26 * Math.abs(Math.sin(i * 0.55) * Math.cos(i * 0.21));
  return `M${x.toFixed(1)} ${320 - amp} V${320 + amp}`;
}).join(" ");

export default function HowItWorks() {
  const section = useRef<HTMLElement>(null);
  const [step, setStep] = useState(0);
  const reduced = useReducedMotion();

  useEffect(() => {
    return onGsap(({ gsap }) => {
      const ctx = gsap.context(() => {
        const tl = gsap.timeline({ defaults: { ease: "power2.inOut" } });
        tl.from(".hw-phone", { opacity: 0, scale: 0.8, transformOrigin: "50% 50%", duration: 1 })
          .addLabel("split")
          .from(".hw-frame", { x: -260, y: (i) => 150 - i * 6, opacity: 0, stagger: 0.06, duration: 1 }, "split")
          .from(".hw-wave", { scaleY: 0, transformOrigin: "50% 50%", opacity: 0, duration: 1 }, "split+=0.2")
          .from(".hw-text", { x: -200, opacity: 0, stagger: 0.1, duration: 0.9 }, "split+=0.3")
          .addLabel("model")
          .fromTo(".hw-flow", { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 1, stagger: 0.1 }, "model")
          .from(".hw-core", { scale: 0, opacity: 0, svgOrigin: "930 320", duration: 1 }, "model+=0.3")
          // dim the shapes once they have "gone into" the model; the labels stay readable
          .to(".hw-signal rect, .hw-signal path", { opacity: 0.25, duration: 0.6 }, "model+=0.8")
          .addLabel("score")
          .from(".hw-score", { y: 40, opacity: 0, stagger: 0.12, duration: 1 }, "score")
          .from(".hw-range", { scaleX: 0, transformOrigin: "0% 50%", duration: 1 }, "score+=0.2");
        const labels = ["split", "model", "score"].map((l) => tl.labels[l] / tl.duration());
        if (reduced) {
          tl.progress(1);
          return;
        }
        tl.eventCallback("onUpdate", () => {
          const p = tl.progress();
          const s = p >= labels[2] ? 3 : p >= labels[1] ? 2 : p >= labels[0] ? 1 : 0;
          setStep((prev) => (prev === s ? prev : s));
        });
        gsap.timeline({
          scrollTrigger: { trigger: section.current, start: "top top", end: "bottom bottom", scrub: 0.6 },
        }).add(tl);
      }, section);
      return () => ctx.revert();
    });
  }, [reduced]);

  return (
    <section ref={section} id="how" className={reduced ? "relative py-32" : "relative h-[320svh]"} aria-labelledby="how-title">
      <div className={reduced ? "" : "sticky top-0 flex h-[100svh] flex-col justify-center overflow-hidden"}>
        <div className="mx-auto grid w-full max-w-[1400px] gap-10 px-6 md:grid-cols-12 md:px-10">
          <div className="md:col-span-4">
            <p className="label">
              <span className="text-accent">02</span> / How it works
            </p>
            <h2 id="how-title" className="display mt-6 text-[clamp(2.8rem,5.5vw,5.5rem)]">
              From pixels to a percentile
            </h2>
            <ol className="mt-10 space-y-6">
              {STEPS.map((s, i) => (
                <li
                  key={s.title}
                  className={`border-l pl-5 transition-[color,border-color] duration-500 ${
                    reduced || i === step ? "border-accent" : "border-line"
                  }`}
                  aria-current={!reduced && i === step ? "step" : undefined}
                >
                  <p className="label">
                    <span className="text-accent">0{i + 1}</span> {s.title}
                  </p>
                  {/* Inactive steps are dimmed by colour, not opacity, so they stay readable (7:1, WCAG AA). */}
                  <p
                    className={`mt-2 text-lg leading-snug transition-colors duration-500 ${
                      reduced || i === step ? "text-paper/90" : "text-muted"
                    }`}
                  >
                    {s.text}
                  </p>
                </li>
              ))}
            </ol>
          </div>

          <figure className="md:col-span-8">
            <svg viewBox="0 0 1200 640" className="h-auto w-full" role="img" aria-labelledby="how-svg-title">
              <title id="how-svg-title">
                Diagram: a video is split into frames, sound and text, which flow into the model and come out as a
                hook percentile with an 80% range.
              </title>
              <defs>
                <radialGradient id="core-glow">
                  <stop offset="0%" stopColor="#d4ff3a" stopOpacity="0.95" />
                  <stop offset="35%" stopColor="#d4ff3a" stopOpacity="0.35" />
                  <stop offset="100%" stopColor="#d4ff3a" stopOpacity="0" />
                </radialGradient>
                <linearGradient id="screen" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#2b2b31" />
                  <stop offset="100%" stopColor="#0f0f12" />
                </linearGradient>
              </defs>

              {/* 1. the video */}
              <g className="hw-phone">
                <rect x="70" y="160" width="160" height="320" rx="24" fill="#16161a" stroke="#3a3a40" strokeWidth="2" />
                <rect x="82" y="172" width="136" height="296" rx="16" fill="url(#screen)" />
                <path d="M138 300 L172 320 L138 340 Z" fill="#ece9e2" opacity="0.8" />
              </g>

              {/* 2. frames, sound, text */}
              <g className="hw-signal">
                {Array.from({ length: 8 }, (_, i) => (
                  <rect
                    key={i}
                    className="hw-frame"
                    x={420 + i * 30}
                    y={120 + (i % 2) * 8}
                    width="40"
                    height="70"
                    rx="5"
                    fill={i < 4 ? "#d4ff3a" : "#2a2a30"}
                    fillOpacity={i < 4 ? 0.85 - i * 0.1 : 1}
                    stroke="#0a0a0b"
                    strokeWidth="2"
                  />
                ))}
                <text x="420" y="225" className="hw-frame" fill="#9a9a93" fontFamily="var(--font-mono)" fontSize="15">
                  FRAMES · 4 FROM THE FIRST 3 S
                </text>
                <path className="hw-wave" d={WAVE} stroke="#ece9e2" strokeWidth="2.4" strokeLinecap="round" />
                <text x="420" y="390" className="hw-wave" fill="#9a9a93" fontFamily="var(--font-mono)" fontSize="15">
                  SOUND · LOUDNESS, SILENCE, TEMPO
                </text>
                {[0, 1, 2].map((i) => (
                  <rect key={i} className="hw-text" x="420" y={450 + i * 22} width={[230, 180, 120][i]} height="10" rx="5" fill="#ece9e2" opacity={0.75 - i * 0.2} />
                ))}
                <text x="420" y="540" className="hw-text" fill="#9a9a93" fontFamily="var(--font-mono)" fontSize="15">
                  TEXT · TITLE + DESCRIPTION
                </text>
              </g>

              {/* 3. flows into the core */}
              {["M680 155 C 800 155, 820 300, 870 312", "M680 320 C 760 320, 800 320, 860 320", "M680 470 C 800 470, 820 340, 870 328"].map(
                (d, i) => (
                  <path key={i} className="hw-flow" d={d} pathLength={1} strokeDasharray="1" fill="none" stroke="#d4ff3a" strokeWidth="2" />
                ),
              )}
              <g className="hw-core">
                <circle cx="930" cy="320" r="120" fill="url(#core-glow)" />
                <circle cx="930" cy="320" r="46" fill="#d4ff3a" />
                <circle cx="930" cy="320" r="70" fill="none" stroke="#d4ff3a" strokeOpacity="0.5" strokeDasharray="4 8" />
                <text x="930" y="440" textAnchor="middle" fill="#9a9a93" fontFamily="var(--font-mono)" fontSize="15">
                  THE MODEL
                </text>
              </g>

              {/* 4. the score */}
              <text className="hw-score" x="1180" y="260" textAnchor="end" fill="#ece9e2" fontFamily="var(--font-display)" fontSize="120">
                79
              </text>
              <text className="hw-score" x="1180" y="295" textAnchor="end" fill="#9a9a93" fontFamily="var(--font-mono)" fontSize="15">
                HOOK PERCENTILE · EXAMPLE
              </text>
              <rect x="1040" y="330" width="140" height="6" rx="3" fill="#2a2a30" />
              <rect className="hw-range" x="1070" y="330" width="80" height="6" rx="3" fill="#d4ff3a" />
              <text className="hw-score" x="1180" y="365" textAnchor="end" fill="#9a9a93" fontFamily="var(--font-mono)" fontSize="15">
                80% RANGE
              </text>
            </svg>
          </figure>
        </div>
      </div>
    </section>
  );
}
