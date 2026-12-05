"use client";

import { useEffect, useRef } from "react";

import SectionIntro from "@/components/ui/SectionIntro";
import { Ph } from "@/components/ui/Placeholder";
import { ph, site } from "@/lib/site";
import { onGsap } from "@/lib/gsap";
import { useReducedMotion } from "@/lib/hooks";

const F = site.final;
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;

function Metric({ label, value, lo, hi, note, fmt = (v: number) => v.toFixed(3) }: {
  label: string;
  value: number;
  lo: number;
  hi: number;
  note: string;
  fmt?: (v: number) => string;
}) {
  return (
    <div className="bg-ink px-6 py-10 md:px-8">
      <p className="label">{label}</p>
      <p className="num mt-4 text-[clamp(2.6rem,4.5vw,4rem)] leading-none">
        {fmt(value)}
        <Ph />
      </p>
      <p className="num mt-3 text-sm text-muted">
        95% CI [{fmt(lo)}, {fmt(hi)}]
        <Ph />
      </p>
      <p className="mt-4 text-base leading-snug text-paper/75">{note}</p>
    </div>
  );
}

/** Ablation: VALIDATION Spearman per input set (where every choice was made), bars with 95% bootstrap
 * whiskers; each row's test Spearman is written under its label, so everything that was measured is shown.
 * HTML, not SVG: an SVG shrinks its text with the screen (unreadable on a phone), while HTML rows can put
 * the long labels above the bars on small screens and beside them on large ones. */
function Ablation() {
  const rows = [...site.ablation].sort((a, b) => b.value - a.value);
  // Room on the right for the value label that sits at the end of each whisker.
  const max = Math.max(0.8, ...rows.map((r) => r.hi + 0.2));
  const pos = (v: number) => (Math.max(0, v) / max) * 100;
  const chosen = site.final.choice;
  const ticks = [0, 0.2, 0.4, 0.6].filter((t) => t <= max);
  const ci = (r: { lo: number; hi: number }) => `[${r.lo.toFixed(3)}, ${r.hi.toFixed(3)}]`;
  return (
    <div role="img" aria-labelledby="abl-title" aria-describedby="abl-desc">
      <p id="abl-title" className="sr-only">Ablation: validation Spearman correlation by input set</p>
      <p id="abl-desc" className="sr-only">
        {rows
          .map((r) => `${r.label}: validation ${r.value} ${ci(r)}, test ${r.test.value} ${ci(r.test)}`)
          .join("; ")}
      </p>
      <ul aria-hidden="true" className="space-y-6 md:space-y-4">
        {rows.map((r) => {
          const hit = r.group === chosen;
          return (
            <li key={r.group} className="grid gap-2 md:grid-cols-[17rem_1fr] md:items-center md:gap-6">
              <span className="md:text-right">
                <span className={`block text-lg leading-tight ${hit ? "text-accent" : "text-paper"}`}>
                  {r.label}
                  {hit && <span className="label ml-2 text-accent">the app</span>}
                </span>
                <span className="num mt-1 block text-sm text-muted">
                  test {r.test.value.toFixed(3)} {ci(r.test)}
                </span>
              </span>
              <div className="relative h-7">
                {ticks.map((t) => (
                  <span key={t} className="absolute inset-y-[-6px] w-px bg-paper/10" style={{ left: `${pos(t)}%` }} />
                ))}
                <div
                  className="abl-bar absolute inset-y-0 left-0 rounded-[3px]"
                  style={{ width: `${pos(r.value)}%`, background: hit ? "#d4ff3a" : "#3a3a40" }}
                />
                <div
                  className="abl-ci absolute top-1/2 h-[2px] -translate-y-1/2 bg-paper"
                  style={{ left: `${pos(r.lo)}%`, width: `${pos(r.hi) - pos(r.lo)}%` }}
                />
                {/* The value at the end of its bar (after the whisker, so the two never overlap). */}
                <span
                  className={`abl-ci num absolute top-1/2 -translate-y-1/2 pl-2 text-sm whitespace-nowrap ${hit ? "text-accent" : "text-paper"}`}
                  style={{ left: `${pos(r.hi)}%` }}
                >
                  {r.value.toFixed(3)}
                  <Ph />
                </span>
              </div>
            </li>
          );
        })}
      </ul>
      <div aria-hidden="true" className="mt-3 grid md:grid-cols-[17rem_1fr] md:gap-6">
        <span className="hidden md:block" />
        <div className="relative h-5">
          {ticks.map((t) => (
            <span key={t} className="num absolute -translate-x-1/2 text-sm text-muted" style={{ left: `${pos(t)}%` }}>
              {t.toFixed(1)}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

const BOXES = [
  { id: "web", x: 20, y: 40, w: 200, label: "Website", sub: "Next.js · Three.js" },
  { id: "api", x: 290, y: 40, w: 200, label: "API", sub: "FastAPI · Pydantic" },
  { id: "redis", x: 560, y: 40, w: 180, label: "Queue", sub: "Redis" },
  { id: "worker", x: 800, y: 40, w: 180, label: "Worker", sub: "Celery · models" },
  { id: "pg", x: 560, y: 190, w: 180, label: "Jobs", sub: "Postgres" },
  { id: "llm", x: 800, y: 190, w: 180, label: "Tips: rule-based", sub: "(local LLM optional)" },
  { id: "data", x: 20, y: 340, w: 200, label: "SnapUGC", sub: "106k labels · 4.5k videos" },
  { id: "wh", x: 290, y: 340, w: 200, label: "Warehouse", sub: "Spark · dbt · DuckDB" },
  { id: "feat", x: 560, y: 340, w: 180, label: "Features", sub: "CLIP · audio · MiniLM" },
  { id: "model", x: 800, y: 340, w: 180, label: "Model", sub: "LightGBM + ranges" },
];
const ARROWS = [
  "M220 75 H290", "M490 75 H560", "M740 75 H800", "M890 110 V190", "M800 225 H740", "M650 190 V110",
  "M220 375 H290", "M490 375 H560", "M740 375 H800", "M890 340 V260",
];

function Architecture() {
  return (
    <svg viewBox="0 0 1000 440" className="h-auto w-full" role="img" aria-labelledby="arch-title arch-desc">
      <title id="arch-title">Architecture</title>
      <desc id="arch-desc">
        Online: the website sends videos to the FastAPI API, which queues a job in Redis; a Celery worker computes
        features, runs the model and the tips, and stores the result in Postgres, which the website polls. Offline:
        SnapUGC data goes through Spark, dbt and DuckDB, then feature extraction, then LightGBM training, which
        produces the model the worker loads.
      </desc>
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill="#d4ff3a" />
        </marker>
      </defs>
      <text x="20" y="22" fill="#9a9a93" fontSize="13" fontFamily="var(--font-mono)">ONLINE · EVERY UPLOAD</text>
      <text x="20" y="322" fill="#9a9a93" fontSize="13" fontFamily="var(--font-mono)">OFFLINE · TRAINING</text>
      <line x1="20" x2="980" y1="290" y2="290" stroke="rgb(236 233 226 / 0.12)" strokeDasharray="4 6" />
      {ARROWS.map((d) => (
        <path key={d} className="arch-arrow" d={d} pathLength={1} strokeDasharray="1" stroke="#d4ff3a" strokeWidth="2" fill="none" markerEnd="url(#arrow)" />
      ))}
      {BOXES.map((b) => (
        <g key={b.id} className="arch-box">
          <rect x={b.x} y={b.y} width={b.w} height="70" rx="12" fill="#121214" stroke="rgb(236 233 226 / 0.25)" />
          <text x={b.x + 16} y={b.y + 30} fill="#ece9e2" fontSize="19" fontFamily="var(--font-serif)">{b.label}</text>
          <text x={b.x + 16} y={b.y + 52} fill="#9a9a93" fontSize="12.5" fontFamily="var(--font-mono)">{b.sub}</text>
        </g>
      ))}
    </svg>
  );
}

/** Phones: the same diagram as two vertical flows of HTML boxes, which reflow and stay readable. */
const FLOWS = [
  { title: "Online · every upload", steps: ["web", "api", "redis", "worker", "llm", "pg"], end: "The website polls the job" },
  { title: "Offline · training", steps: ["data", "wh", "feat", "model"], end: "The worker loads this model" },
];

function ArchitectureVertical() {
  const box = (id: string) => BOXES.find((b) => b.id === id)!;
  return (
    <div className="grid gap-10">
      {FLOWS.map((f) => (
        <div key={f.title}>
          <p className="label mb-4">{f.title}</p>
          <ol className="grid gap-0">
            {f.steps.map((id, i) => (
              <li key={id} className="arch-box">
                {i > 0 && (
                  <span aria-hidden="true" className="block py-1 pl-6 text-lg leading-none text-accent">
                    ↓
                  </span>
                )}
                <div className="rounded-xl border border-paper/25 bg-[#121214] px-4 py-3">
                  <p className="font-serif text-xl">{box(id).label}</p>
                  <p className="font-mono text-sm text-muted">{box(id).sub}</p>
                </div>
              </li>
            ))}
          </ol>
          <p className="mt-2 pl-6 font-mono text-sm text-muted">
            <span aria-hidden="true" className="text-accent">
              ↳{" "}
            </span>
            {f.end}
          </p>
        </div>
      ))}
    </div>
  );
}

export default function Results() {
  const ref = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    if (reduced) return;
    return onGsap(({ gsap }) => {
      const ctx = gsap.context(() => {
        gsap.from(".abl-bar", {
          scaleX: 0,
          transformOrigin: "0% 50%",
          stagger: 0.08,
          duration: 1.2,
          ease: "expo.out",
          scrollTrigger: { trigger: ".abl-wrap", start: "top 75%" },
        });
        gsap.from(".abl-ci", { opacity: 0, stagger: 0.08, delay: 0.6, duration: 0.6, scrollTrigger: { trigger: ".abl-wrap", start: "top 75%" } });
        const arch = { trigger: ".arch-wrap", start: "top 75%" };
        gsap.from(".arch-box", { opacity: 0, y: 20, stagger: 0.07, duration: 0.8, ease: "power3.out", scrollTrigger: arch });
        gsap.fromTo(".arch-arrow", { strokeDashoffset: 1 }, { strokeDashoffset: 0, stagger: 0.08, delay: 0.5, duration: 0.7, scrollTrigger: arch });
      }, ref);
      return () => ctx.revert();
    });
  }, [reduced]);

  const C = F.context;
  const row = (g: string) => site.ablation.find((r) => r.group === g)!;
  const withSpeech = row("F"); // + Whisper (tried, not served)
  const visual = row("E"); // served model's inputs
  return (
    <section ref={ref} id="results" className="relative border-t border-line py-28 md:py-40" aria-labelledby="results-title">
      <SectionIntro index="06" label="Results" id="results-title" title={<>Honest numbers</>}>
        <p>
          Every model was chosen on a validation set. The test set was looked at twice: first for the speech
          model ({site.final.test_looks[0].srocc.toFixed(3)}
          <Ph />
          ), then for the model the app uses after speech proved impossible to reproduce on the server (
          {site.final.test_looks[1].srocc.toFixed(3)}
          <Ph />
          ). Both are reported; see the{" "}
          <a href="#limits" className="underline decoration-accent underline-offset-4 hover:text-paper">
            honest limits
          </a>
          . Brackets are 95% bootstrap confidence intervals.
        </p>
      </SectionIntro>

      <div className="mx-auto mt-16 grid max-w-[1400px] gap-px border-y border-line bg-line md:grid-cols-4">
        <Metric label="Ranking (Spearman)" {...F.srocc} note={`Does the model put ${ph(F.n.test)} unseen videos in the right order? 0 = random, 1 = perfect.`} />
        <Metric label="Linear fit (Pearson)" {...F.plcc} note="How well predicted and true hook scores line up." />
        <Metric label="Average error" {...F.mae} note="Mean distance from the true score, on the 0-1 scale. Always guessing 0.5 scores 0.25." />
        <Metric
          label="80% range coverage"
          {...F.range_coverage}
          fmt={pct}
          note={`Share of test videos whose true score fell inside their range (target 80%; ${ph(pct(F.range_coverage.raw))} before calibration).`}
        />
      </div>

      <div className="mx-auto mt-24 grid max-w-[1400px] gap-12 px-6 md:grid-cols-12 md:px-10">
        <div className="md:col-span-4">
          <h3 className="display text-[clamp(2.2rem,3.5vw,3.4rem)]">What actually predicts a hook?</h3>
          <p className="mt-6 text-lg leading-snug text-paper/80">
            Ablation: each row adds one kind of information, scored on the same {F.n.val}
            <Ph /> validation videos. The highlighted bar (E) is what the app uses. Whiskers show the 95% interval:
            where they overlap, the difference may be luck.
          </p>
          <p className="mt-6 text-lg leading-snug text-paper/80">
            On all {site.text_model.n_test.toLocaleString("en-US")} test videos, text alone reaches{" "}
            <span className="num">{site.text_model.srocc.value}</span> [{site.text_model.srocc.lo},{" "}
            {site.text_model.srocc.hi}]
            <Ph />, against <span className="num">{site.text_model.baseline_srocc.value}</span>
            <Ph />{" "}
            for the best simple baseline.
          </p>
          <p className="mt-6 text-lg leading-snug text-paper/80">
            On the same {F.n.test}
            <Ph /> test videos, text alone scores <span className="num">{C.text_only.value}</span>
            <Ph /> and the hand-made video features alone <span className="num">{C.handcrafted_only.value}</span>
            <Ph />.
          </p>
          {/* Honesty note: speech was tried and dropped (DECISIONS.md, 5 Dec). Numbers come from the F and E rows. */}
          <p className="mt-6 text-lg leading-snug text-paper/80">
            We tried speech features too (Whisper transcripts): they added only{" "}
            <span className="num">{(withSpeech.value - visual.value).toFixed(3)}</span>
            <Ph /> on validation, and Whisper didn&apos;t give the same transcript twice for many videos, so a new
            upload couldn&apos;t be scored like the training videos. We dropped them: the app looks at frames,
            sound levels and text, not at what is said.
          </p>
        </div>
        <figure className="abl-wrap md:col-span-8">
          <Ablation />
          <figcaption className="label mt-3">
            Bars: validation Spearman (where every choice was made), with 95% whiskers. Under each label: the same
            model on the test set. Higher is better.
          </figcaption>
        </figure>
      </div>

      <div className="mx-auto mt-28 max-w-[1400px] px-6 md:px-10">
        <h3 className="display text-[clamp(2.2rem,3.5vw,3.4rem)]">How it fits together</h3>
        {/* An SVG can't reflow like text: wide screens get the diagram, phones the same boxes stacked vertically. */}
        <figure className="arch-wrap mt-10">
          <div className="hidden md:block">
            <Architecture />
          </div>
          <div className="md:hidden">
            <ArchitectureVertical />
          </div>
        </figure>
      </div>
    </section>
  );
}
