import Link from "next/link";

import { Contents, ReadingTime, type Section } from "@/components/paper/Paper";
import { Ph } from "@/components/ui/Placeholder";
import { LINKS } from "@/lib/links";
import { site } from "@/lib/site";

import { AblationFigure, ArchitectureFigure, DeadLinksFigure, ModelWindowFigure } from "./Figures";

/*
 * /research: the long-form write-up on paper. Everything from the old one-page Problem, How it works,
 * Data, Results and Limits sections lives here now. Every number comes from site.json (via `site`).
 */

const D = site.dataset;
const F = site.final;
const M = site.model;
const T = site.text_model;
const C = F.context;
const R = F.robustness;
const P = F.pair_accuracy; // how often pairs were ordered right, below and at the "too close" cut-off
const f3 = (v: number) => v.toFixed(3);
const ci = (m: { lo: number; hi: number }, fmt = f3) => `[${fmt(m.lo)}, ${fmt(m.hi)}]`;
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
const n = (v: number) => v.toLocaleString("en-US");
const row = (g: string) => site.ablation.find((r) => r.group === g)!;
const looks = Object.fromEntries(F.test_looks.map((l) => [l.group, l.srocc]));

const SECTIONS: Section[] = [
  { id: "opening", title: "Why the opening matters" },
  { id: "data", title: "The data, and the links that died" },
  { id: "model", title: "What the model looks at" },
  { id: "results", title: "Results" },
  { id: "wrong", title: "What went wrong along the way" },
  { id: "limits", title: "Limits" },
  { id: "reproduce", title: "Reproduce it" },
];

function H2({ id, children }: { id: string; children: React.ReactNode }) {
  return (
    <h2 id={id} className="heading mt-16 mb-5 scroll-mt-24 font-sans text-xl">
      {children}
    </h2>
  );
}

function H3({ children }: { children: React.ReactNode }) {
  return <h3 className="mt-10 mb-3 font-sans text-lg font-semibold">{children}</h3>;
}

/** A footnote mark in the text; the note itself is at the end of the article. */
function Fn({ id }: { id: number }) {
  return (
    <sup className="font-sans text-sm">
      <a href={`#fn${id}`} id={`fnref${id}`} className="link" aria-label={`Footnote ${id}`}>
        {id}
      </a>
    </sup>
  );
}

function Code({ children }: { children: string }) {
  return (
    <pre className="my-5 max-w-[680px] overflow-x-auto rounded-[4px] bg-panel px-4 py-3 font-mono text-sm leading-relaxed">
      <code>{children}</code>
    </pre>
  );
}

/** One "what went wrong" story: what happened, what I did, what I learned. */
function Story({ title, children, learned }: { title: string; children: React.ReactNode; learned: string }) {
  return (
    <div>
      <H3>{title}</H3>
      <p>{children}</p>
      <p className="mt-3 border-l-2 border-line pl-4 text-muted">
        <span className="font-sans text-base font-medium text-fg">What I learned: </span>
        {learned}
      </p>
    </div>
  );
}

export default function Research() {
  const metrics = [
    { name: "Ranking (Spearman)", m: F.srocc, fmt: f3, means: `Does the model put the ${F.n.test} test videos in the right order? 0 is random, 1 is perfect.` },
    { name: "Linear fit (Pearson)", m: F.plcc, fmt: f3, means: "How well predicted and true scores line up." },
    { name: "Average error", m: F.mae, fmt: f3, means: `Mean distance from the true score on the 0 to 1 scale. Always guessing 0.5 scores ${f3(C.always_half_mae)}.` },
    {
      name: "80% range coverage",
      m: F.range_coverage,
      fmt: pct,
      means: `Share of test videos whose true score fell inside their 80% range (${pct(F.range_coverage.raw)} before calibration).`,
    },
  ];

  return (
    <div className="mx-auto max-w-[1280px] px-5 py-12 md:px-8 md:py-20 lg:grid lg:grid-cols-12 lg:gap-8">
      <aside className="hidden lg:col-span-3 lg:block">
        <div className="sticky top-24">
          <Contents sections={SECTIONS} />
        </div>
      </aside>

      <article id="article" className="min-w-0 font-serif text-lg leading-[1.6] lg:col-span-9">
        <header className="max-w-[680px] font-sans">
          <h1 className="heading text-2xl md:text-3xl">How I built a model that scores a video&rsquo;s opening</h1>
          <p className="mt-4 text-muted">
            Manan Sharma · December 2026 · <ReadingTime target="article" />
          </p>
          <div className="mt-8 border-y border-line py-4 lg:hidden">
            <Contents sections={SECTIONS} />
          </div>
        </header>

        <div className="max-w-[680px]">
          <p className="mt-10">
            ViralLens takes a short video and estimates how its first seconds compare with Snapchat Spotlight videos.
            This is the write-up behind it: where the data came from, what the model looks at, how well it works,
            what went wrong on the way, and where it falls short. You can{" "}
            <Link href="/analyze" className="link">
              try it on your own video
            </Link>
            .
          </p>

          <H2 id="opening">Why the opening matters</H2>
          <p>
            On a short-video feed, people decide within seconds whether to stay or swipe. A strong opening doesn&rsquo;t
            make a video good, but a weak one means fewer people see the rest.
          </p>
          <p className="mt-5">
            The score I predict comes from SnapUGC, a research dataset of Snapchat Spotlight videos. For each video it
            gives the <em>engagement continuation rate</em>: how likely a viewer is to keep watching past the first 5
            seconds, released as a rank from 0 to 1 among the dataset&rsquo;s videos. A score of 0.9 means more viewers
            stayed than for 90% of them. The website shows it times 100, as in &ldquo;better than about 79% of videos
            in the dataset&rdquo;.
          </p>
          <p className="mt-5">
            So the question the model answers is narrow on purpose: compared with these Snapchat videos, how likely is
            a viewer to get past your first 5 seconds?
          </p>

          <H2 id="data">The data, and the links that died</H2>
          <p>
            The labelled part of SnapUGC lists {n(D.labelled_videos)}
            <Ph /> videos, each with its score, title, description and a download link. Another{" "}
            {n(D.unlabelled_videos)} videos come without scores, so they can&rsquo;t be used to test anything.
          </p>
          <p className="mt-5">
            I tested {D.links_tested}
            <Ph /> download links, 20 from each tenth of the score range (a decile). {pct(D.dead_share)} were dead, and
            not at random: the stronger the opening, the more likely its link had died.
          </p>
        </div>

        <DeadLinksFigure n={1} />

        <div className="max-w-[680px]">
          <p>
            Links that still worked had an average score of {f3(D.alive_mean_ecr)}
            <Ph />; dead ones {f3(D.dead_mean_ecr)}
            <Ph />. Training only on the survivors would have taught the model that strong openings barely exist.
          </p>
          <p className="mt-5">
            So I used a public mirror of the dataset that has every video, and took {D.per_decile}
            <Ph /> from each decile: {n(D.videos_downloaded)} videos, with weak and strong openings equally
            represented. They were split by a hash of each video&rsquo;s Id into {n(F.n.train)} for training,{" "}
            {F.n.val} for validation (every choice was made there) and {F.n.test} for the final test.
          </p>
          <p className="mt-5">
            Titles and descriptions exist for every labelled video, not just the downloaded ones, so the text model
            learned from all of them and was tested on {n(T.n_test)} videos.
          </p>

          <H2 id="model">What the model looks at</H2>
          <p>
            A video goes in as an .mp4 or .mov, 5 to 90 seconds long. The app turns it into {M.inputs} numbers, from
            three kinds of information:
          </p>
          <ul className="mt-5 list-disc space-y-2 pl-6">
            <li>
              <strong className="font-semibold">{M.handmade} hand-made features</strong> of the picture and the sound:
              cuts, the time to the first cut, motion, brightness, contrast, loudness, silence and tempo, many of them
              measured in the first {M.hook_seconds} seconds only.
            </li>
            <li>
              <strong className="font-semibold">{M.text_score} text score</strong>: what a separate text model, trained on
              titles and descriptions (word counts and MiniLM sentence embeddings), predicts from yours.
            </li>
            <li>
              <strong className="font-semibold">{M.clip_components} numbers for what the video looks like</strong>: {M.frames}{" "}
              frames go through CLIP, an image model, and are squeezed into {M.clip_components} components.
            </li>
          </ul>
        </div>

        <ModelWindowFigure n={2} />

        <div className="max-w-[680px]">
          <p>
            A LightGBM model (boosted decision trees, {M.leaves} leaves each, at least {M.min_per_leaf} videos per leaf)
            weighs those numbers into one score. Two more LightGBM models predict the low and high ends of an 80%
            range, widened slightly on validation so that it really holds about 80% of the time. Each score is split
            into reasons with TreeSHAP, which says how many points each input added or took away; that is the &ldquo;What
            moved the score&rdquo; list in every report.
          </p>
          <p className="mt-5">
            The similar videos in a report are the training videos that look most like yours to CLIP. Only their
            statistics are shown, never their frames, titles or links.
          </p>
        </div>

        <ArchitectureFigure n={3} />

        <div className="max-w-[680px]">
          <H2 id="results">Results</H2>
          <p>
            Every model was chosen on the validation set. Below are the served model&rsquo;s scores on the{" "}
            {F.n.test} test videos it never saw, with 95% confidence intervals in brackets.
            <Fn id={1} />
          </p>
          <div className="mt-6">
            <table className="w-full border-collapse font-sans text-base">
              <caption className="sr-only">Test results of the served model</caption>
              <thead>
                <tr className="border-b border-fg text-left text-sm">
                  <th scope="col" className="py-2 pr-4 font-medium">Measure</th>
                  <th scope="col" className="py-2 pr-4 font-medium">Test</th>
                  <th scope="col" className="hidden py-2 font-medium sm:table-cell">What it means</th>
                </tr>
              </thead>
              <tbody>
                {metrics.map((r) => (
                  <tr key={r.name} className="border-b border-line align-top">
                    <th scope="row" className="py-3 pr-4 text-left font-medium">
                      {r.name}
                      {/* phones: the explanation goes under the name instead of in a third column */}
                      <span className="mt-1 block text-sm font-normal text-muted sm:hidden">{r.means}</span>
                    </th>
                    <td className="num py-3 pr-4 whitespace-nowrap">
                      {r.fmt(r.m.value)}
                      <Ph />
                      <span className="block text-sm text-muted">{ci(r.m, r.fmt)}</span>
                    </td>
                    <td className="hidden py-3 text-muted sm:table-cell">{r.means}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-6">
            A Spearman of {f3(F.srocc.value)} means the model orders videos clearly better than chance, but far from
            perfectly. On the same test videos, the text alone scores {f3(C.text_only.value)}
            <Ph /> and the hand-made video features alone {f3(C.handcrafted_only.value)}
            <Ph />. On all {n(T.n_test)} labelled test videos, the text model reaches {f3(T.srocc.value)} {ci(T.srocc)}
            <Ph />, against {f3(T.baseline_srocc.value)} for the best simple baseline.
          </p>

          <H3>What each kind of input adds</H3>
          <p>
            To see what actually predicts a strong opening, I trained the same model on growing sets of inputs, one
            kind at a time.
          </p>
        </div>

        <AblationFigure n={4} />

        <div className="max-w-[680px]">
          <p>
            The text and the hand-made features are about equally useful on their own, and they add up. What the
            video looks like (CLIP) adds the most after that, which is why row {F.choice} is the app.
          </p>
          <p className="mt-5">
            I also tried speech: Whisper transcripts of what is said. On validation they added only{" "}
            {f3(row("F").value - row("E").value)}
            <Ph />, and Whisper didn&rsquo;t give the same transcript twice for many videos (it falls back to random
            sampling when unsure), and its Mac-only library can&rsquo;t run on a Linux server. A new upload couldn&rsquo;t
            be scored the way the training videos were, so speech was tried and dropped: the app looks at frames, sound
            levels and text, not at what is said. A PyTorch model that fused everything, speech included, did worse and
            was dropped too.
          </p>
          <p className="mt-5">
            One thing to know: the test set was looked at twice. First for the model with speech (
            <span className="num">{f3(looks.F)}</span>), then, after speech proved impossible to reproduce on the server,
            for the model the app uses (<span className="num">{f3(looks.E)}</span>). The switch was decided on
            validation numbers and on the server problem, not on the test score, and both results are reported.
          </p>

          <H3>Two other checks</H3>
          <p>
            <strong className="font-semibold">Re-exported videos keep their scores.</strong> {R.n} validation videos
            re-exported the way a phone would (1080p, another encoder) moved by {R.mean_shift_points} points on average
            and kept their order: Spearman {f3(R.spearman)} with the originals.
          </p>
          <p className="mt-5">
            <strong className="font-semibold">Comparing two edits needs a margin.</strong> On all {n(P.pairs)} pairs
            of validation videos, the model put the stronger opening first only {pct(P.below_lowest)} to{" "}
            {pct(P.below_highest)} of the time when the predicted scores were under {F.too_close_points} points apart
            (a coin flip gets 50%), and {pct(P.at_cutoff)} at {F.too_close_points} points. I put the cut-off where it
            first reaches {Math.round(P.target * 100)}%. So{" "}
            <Link href="/compare" className="link">
              Compare
            </Link>{" "}
            says &ldquo;too close to call&rdquo; below that.
          </p>

          <H2 id="wrong">What went wrong along the way</H2>
          <p>
            The project log lists every problem I hit, with what I did about it. These five changed how I work.
          </p>

          <Story
            title="One random seed, two random steps"
            learned="reusing one seed for two random steps can quietly tie them together. Split by something fixed, like a hash."
          >
            I picked the {n(D.videos_downloaded)} videos with a random seed, then split them into train and test with the
            same seed. The two draws followed the same random sequence, and almost every picked video landed in the
            training set. I switched to splitting by a hash of each video&rsquo;s Id, which can&rsquo;t line up with
            anything else.
          </Story>

          <Story
            title="A feature that described the hosting, not the video"
            learned='before training, ask of every input: "can the app compute this from an upload, the same way?"'
          >
            One of the top five reasons in an early model was which website hosted the download link. It predicted the
            score in the dataset, but it says nothing about the video, and an upload has no link at all. I removed it and
            retrained the text model. It scored slightly lower on validation, and now it only uses what an upload has.
          </Story>

          <Story
            title="Three libraries that couldn't share a process"
            learned="a silent crash is a native crash and 0% CPU forever is a wait. A workaround that seems fine isn't a fix."
          >
            On macOS, PyTorch, FAISS and LightGBM each bring their own copy of the OpenMP threading library. Together
            they either crashed without a message or hung forever at 0% CPU, waiting on each other. Loading them in a
            different order seemed to help in small tests, then failed when the real model loaded. The fix was to never
            put them in one process: plain NumPy for the similar-video search, and the other two in separate processes.
          </Story>

          <Story
            title="A server image that worked by accident"
            learned="list what you really depend on; &ldquo;it works&rdquo; can rest on something another package happened to install."
          >
            Swapping the server&rsquo;s ffmpeg for a standalone build made LightGBM and OpenCV fail to load. The old
            ffmpeg package had been installing system libraries they needed, as a side effect. Now those libraries
            are installed on purpose, and building the image imports every compiled package, so a missing library
            breaks the build instead of the first upload.
          </Story>

          <Story
            title="The language model that rephrased by deleting"
            learned="test a guard against what the model actually does, not only against what you feared."
          >
            The tips can be reworded by a small local language model. Asked only to rephrase, it turned &ldquo;Your
            first cut comes at 19.7 s, while strong hooks tend to cut by about 5.0 s: try cutting sooner&rdquo; into
            &ldquo;Try cutting to a new shot sooner&rdquo;: friendlier and useless. My check only caught numbers it
            added, not numbers it removed. Now a rephrasing must keep every number, or the plain rule-based tips are
            used, and those are the default.
          </Story>

          <H2 id="limits">Limits</H2>
          <p>Read these before you trust a number.</p>
          <ul className="mt-5 space-y-4">
            {[
              ["Trained on Snapchat data.", "The scores come from Snapchat Spotlight viewers. Other apps have other audiences."],
              ["No per-platform scores.", "There is no Instagram, TikTok or YouTube score here, and I won't pretend there is."],
              [
                "A research demo, not a guarantee.",
                `The model orders videos better than chance but far from perfectly. One video's 80% range is wide: about ${Math.round(F.range_coverage.width * 100)} points on average.`,
              ],
              [
                "The same creator can be in training and test.",
                `Videos were split one by one, not by creator (the dataset has no creator Id). On the ${F.same_creator.n_far} test videos with no look-alike in training, Spearman is ${f3(F.same_creator.srocc_far)} instead of ${f3(F.srocc.value)}: new creators may see slightly lower accuracy.`,
              ],
              [
                "The test set was looked at twice.",
                `First for the model with speech (${f3(looks.F)}), then for the app's model (${f3(looks.E)}) after speech was dropped. The switch was decided on validation and on the server problem; both results are reported.`,
              ],
              [
                "What is said isn't used.",
                "Speech features added little on validation and gave different transcripts for the same video, so a server couldn't score an upload like the training videos. The app looks at frames, sound levels and text only.",
              ],
              ["No silent videos in training.", "Every training video had sound, so a silent upload is outside what the model learned. The app warns you when that happens."],
              [
                "Re-encoding moves scores a little.",
                `${R.n} videos re-exported like a phone moved by ${R.mean_shift_points} points on average and kept their order (Spearman ${f3(R.spearman)}). Filters, crops and other edits weren't tested.`,
              ],
              [
                "Survivorship bias.",
                "Only videos that were posted and stayed online are in the dataset, and the downloads come from an unofficial mirror because most original links were dead.",
              ],
              [
                "Research use only.",
                "SnapUGC is a research dataset and the mirror has no stated licence, so this project is for learning and research. Similar videos are shown as statistics only; no one else's video, title or link appears here.",
              ],
              [
                "Not comparable with the 2025 SnapUGC challenge.",
                "The challenge used its own hidden test set and a second score this project doesn't have. My test set is a held-out part of the labelled data, so my numbers can't be put on that leaderboard.",
              ],
              ["The tips are generic.", "They come from rules (or a small local language model that must keep every number). They point at what the model reacted to; they aren't editing advice from a person."],
            ].map(([head, text]) => (
              <li key={head} className="border-t border-line pt-4">
                <strong className="font-sans text-base font-semibold">{head}</strong> {text}
              </li>
            ))}
          </ul>
          <p id="limits-more" className="mt-5">
            The{" "}
            <Link href="/model-card" className="link">
              model card
            </Link>{" "}
            lists the same limits next to the model&rsquo;s full description.
          </p>

          <H2 id="reproduce">Reproduce it</H2>
          <p>
            The code is on{" "}
            <a href={LINKS.github} className="link">
              GitHub
            </a>
            . You need Python 3.12 with uv, Node 22 with pnpm, and ffmpeg. The quickest start runs the website with a
            mock API (no models, no data):
          </p>
          <Code>{`uv sync --no-default-groups --group dev
uv run --no-sync uvicorn virallens.serving.mock_api:app --port 8000 &
cd web && pnpm install && pnpm dev     # http://localhost:3000`}</Code>
          <p>
            The full app needs the trained model in <code className="font-mono text-base">models/serving/</code>, which
            isn&rsquo;t in git. With the data downloaded, train it and export the website&rsquo;s numbers:
          </p>
          <Code>{`uv run python -m virallens.models.final       # trains the served model
uv run python -m virallens.serving.web_data   # writes web/src/data/site.json`}</Code>
          <p>Or run everything (Postgres, Redis, API, worker, website) with Docker:</p>
          <Code>{`cp .env.example .env && docker compose up --build`}</Code>
          <p>
            The tests: <code className="font-mono text-base">uv run --no-sync pytest -m &quot;not slow&quot;</code> for
            the fast ones (they run in CI), and <code className="font-mono text-base">pnpm test</code> in{" "}
            <code className="font-mono text-base">web/</code>. The slow parity and robustness tests need the data and
            the models. Fonts and libraries are credited in{" "}
            <a href={`${LINKS.github}/blob/main/web/CREDITS.md`} className="link">
              CREDITS.md
            </a>
            .
          </p>

          <section aria-label="Footnotes" className="mt-16 border-t border-line pt-6 font-sans text-sm text-muted">
            <ol className="list-decimal space-y-2 pl-5">
              <li id="fn1">
                The intervals come from bootstrapping: scoring the model again on many random resamples of the test
                videos and keeping the middle 95% of the results. Where two intervals overlap, the difference between
                them may be luck.{" "}
                <a href="#fnref1" className="link" aria-label="Back to the text">
                  ↩
                </a>
              </li>
            </ol>
          </section>
        </div>
      </article>
    </div>
  );
}
