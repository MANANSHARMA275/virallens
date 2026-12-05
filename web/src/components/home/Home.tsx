"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import ClipReport, { marks, Transport } from "@/components/report/ClipReport";
import LazyCanvas from "@/components/three/LazyCanvas";
import Timeline from "@/components/timeline/Timeline";
import example from "@/data/example-report.json";
import type { AnalyzeResult } from "@/lib/api";
import { useLiteMode } from "@/lib/device";
import { useReducedMotion } from "@/lib/hooks";
import { WINDOW } from "@/lib/moments";
import { useVideoClock } from "@/lib/playback";
import { site } from "@/lib/site";
import { useClip, type Clip } from "@/lib/useClip";

// three.js only loads on capable desktops, after the page is idle (lib/device.ts, LazyCanvas).
const PhoneScene = dynamic(() => import("@/components/three/Phone"), { ssr: false });

const result = example.result as unknown as AnalyzeResult;
const POSTER = "/media/countdown-poster.jpg";

/**
 * The hero: the phone and the timeline share ONE <video> and one clock. Kept in its own component so the
 * clock's 60-per-second updates re-render only this part of the page.
 */
function Hero({ clip }: { clip: Clip }) {
  const video = useRef<HTMLVideoElement>(null);
  const [videoEl, setVideoEl] = useState<HTMLVideoElement | null>(null);
  // A stable callback ref: React calls it once on mount (a new function each render would detach and
  // re-attach the element every frame, which unmounted the 3D canvas).
  const attach = useCallback((el: HTMLVideoElement | null) => {
    video.current = el;
    setVideoEl(el);
  }, []);
  const clock = useVideoClock(video, { loop: true });
  const reduced = useReducedMotion();
  const lite = useLiteMode();
  // The clip plays by itself only on capable desktops; phones and light devices see the poster and a
  // Play button (a looping video re-rendering the timeline 60 times a second is too much for them).
  useEffect(() => {
    if (lite === false && !reduced) void video.current?.play();
  }, [lite, reduced]);
  const [canvasOn, setCanvasOn] = useState(false);
  const { markers, shades } = useMemo(() => marks(result, clip), [clip]);
  const cut = result.video.seconds_to_first_cut ?? 0;

  // While the clip plays, each marker appears as the playhead reaches it (and again on every loop).
  const reveal = clock.playing ? clock.time : WINDOW;
  const time = clock.playing || clock.time > 0 ? clock.time : reduced ? cut : 0;

  return (
    <section className="mx-auto grid max-w-[1280px] gap-10 px-5 pt-12 pb-16 md:grid-cols-12 md:gap-8 md:px-8 md:pt-20">
      <div className="md:col-span-5 md:pt-6">
        <h1 className="heading text-2xl md:text-3xl">How strong is the opening of your video?</h1>
        <p className="mt-6 max-w-md text-lg text-muted">
          I trained a model on {site.dataset.videos_downloaded.toLocaleString("en-US")} Snapchat Spotlight videos. It
          estimates how your opening ranks against them and shows which moments moved the score.
        </p>
        <div className="mt-8 flex flex-wrap items-center gap-6">
          <Link href="/analyze" className="btn-primary">
            Analyze a video
          </Link>
          <a href="#example" className="link">
            See an example report
          </a>
        </div>
      </div>

      <div className="min-w-0 md:col-span-7">
        <div className="relative mx-auto h-[300px] md:h-[420px]">
          {/* The clip itself. Flat on phones, weak devices and before the 3D is ready; on capable
              desktops it becomes the 3D phone's screen (and this element is hidden, still playing). */}
          <video
            ref={attach}
            src={example.clip}
            poster={POSTER}
            muted
            loop
            playsInline
            preload="auto"
            onPlay={() => clock.setPlaying(true)}
            onPause={() => clock.setPlaying(false)}
            aria-label="A made-up 6-second countdown clip"
            className={`absolute top-0 left-1/2 h-full -translate-x-1/2 rounded-[18px] border-4 border-[#26282c] object-cover transition-opacity duration-300 ${
              canvasOn ? "opacity-0" : "opacity-100"
            }`}
            style={{ aspectRatio: "9 / 16" }}
          />
          {videoEl && (
            <LazyCanvas
              className="absolute inset-0"
              camera={{ position: [0, 0, 4.6], fov: 35 }}
              onCreated={() => setCanvasOn(true)}
            >
              <PhoneScene video={videoEl} still={reduced} />
            </LazyCanvas>
          )}
        </div>

        <div className="mt-6 space-y-3">
          <Transport
            playing={clock.playing}
            onToggle={clock.playing ? clock.pause : clock.play}
            time={time}
            label="clip"
          />
          <Timeline
            label="First 5 seconds of the countdown clip"
            strip={clip.strip}
            wave={clip.wave}
            markers={markers}
            shades={shades}
            time={time}
            onSeek={(t) => {
              clock.pause();
              clock.seek(t);
            }}
            reveal={reveal}
            busy={clip.reading}
            compact
          />
          <p className="text-sm text-muted">
            The red mark is the first cut the model found; shaded stretches are silent. Drag the playhead to scrub.
          </p>
        </div>
      </div>
    </section>
  );
}

export default function Home() {
  const clip = useClip(example.clip); // read once, shared by the hero and the example report
  return (
    <>
      <Hero clip={clip} />

      <section id="example" className="border-t border-line">
        <div className="mx-auto grid max-w-[1280px] gap-8 px-5 py-16 md:grid-cols-12 md:px-8">
          <div className="md:col-span-4 lg:col-span-3">
            <h2 className="heading text-xl">Example report</h2>
            <p className="mt-3 text-muted">
              A real analysis of the clip above: a 6-second countdown I made for this page, with the title &ldquo;
              {example.title}&rdquo;. Your report looks the same.
            </p>
          </div>
          <div className="min-w-0 md:col-span-8 lg:col-span-9">
            <ClipReport clip={clip} result={result} name="the countdown clip" />
          </div>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="mx-auto max-w-[1280px] px-5 py-16 md:px-8">
          <h2 className="sr-only">More</h2>
          <ul className="max-w-2xl divide-y divide-line border-y border-line">
            {[
              { href: "/compare", title: "Compare two edits", text: "Two versions of one video, one playhead through both, and a verdict." },
              { href: "/research", title: "How I built it", text: "The data, the model, the results with their error bars, and what went wrong." },
              { href: "/research#limits", title: "Limits", text: "What the score can't tell you, and where the model is weaker." },
            ].map((l) => (
              <li key={l.href}>
                <Link href={l.href} className="group flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-4">
                  <span className="text-lg font-medium group-hover:underline">{l.title}</span>
                  <span className="text-sm text-muted">{l.text}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </>
  );
}
