import { site } from "@/lib/site";

const GITHUB = "https://github.com/MANANSHARMA275/virallens";
const F = site.final;
const R = F.robustness;
const looks = Object.fromEntries(F.test_looks.map((l) => [l.group, l.srocc]));

export default function Footer() {
  return (
    <footer id="limits" className="relative overflow-hidden border-t border-line pt-24 pb-10" aria-labelledby="limits-title">
      <div className="mx-auto grid max-w-[1400px] gap-12 px-6 md:grid-cols-12 md:px-10">
        <div className="md:col-span-5">
          <p className="label">
            <span className="text-accent">07</span> / Honest limits
          </p>
          <h2 id="limits-title" className="display mt-6 text-[clamp(2.6rem,5vw,4.8rem)]">
            Read this before you trust a number
          </h2>
        </div>
        <ul className="space-y-5 text-lg leading-snug text-paper/85 md:col-span-7">
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">Trained on Snapchat data.</strong> The labels come from
            Snapchat Spotlight viewers (the SnapUGC dataset). Other apps have other audiences.
          </li>
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">No per-platform scores.</strong> There is no Instagram,
            TikTok or YouTube score here, and we won&apos;t pretend there is.
          </li>
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">A research demo, not a guarantee.</strong> The model ranks
            videos better than chance but far from perfectly; the 80% range shows how unsure it is.
          </li>
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">The same creator can be in training and test.</strong> Videos
            were split one by one, not by creator. On the {F.same_creator.n_far} test videos with no look-alike in
            training, the ranking score is {F.same_creator.srocc_far.toFixed(3)} instead of {F.srocc.value.toFixed(3)}.
          </li>
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">The test set was looked at twice.</strong> First for the model
            with speech ({looks.F.toFixed(3)}), then for the app&apos;s model ({looks.E.toFixed(3)}) after speech was
            dropped. The switch was decided on validation and on the server problem, not on the test score; both
            results are reported.
          </li>
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">What is said isn&apos;t used.</strong> Speech features (Whisper)
            added little on validation and gave different transcripts for the same video, so a server couldn&apos;t
            score an upload like the training videos. The app looks at frames, sound levels and text only.
          </li>
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">No silent videos in training.</strong> Every training video had
            sound, so a silent upload is outside what the model learned; the app warns you when that happens.
          </li>
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">Re-encoding moves scores a little.</strong> {R.n} videos
            re-exported like a phone (1080p, another encoder) moved by {R.mean_shift_points} points on average and kept
            their order (Spearman {R.spearman.toFixed(3)} with the originals). Filters, crops and other edits
            weren&apos;t tested.
          </li>
          <li className="border-t border-line pt-5">
            <strong className="font-normal text-paper">Research use only.</strong> The dataset mirror is an
            unofficial re-upload with no stated license, so this project is for learning and research. Similar
            videos are shown as statistics only; no one else&apos;s video, title or link appears here.
          </li>
        </ul>
      </div>

      <div className="mx-auto mt-24 flex max-w-[1400px] flex-col gap-6 px-6 md:flex-row md:items-end md:justify-between md:px-10">
        <p className="display text-[clamp(4rem,14vw,13rem)] leading-[0.8] text-paper/10" aria-hidden="true">
          ViralLens
        </p>
        <nav aria-label="Footer" className="label flex flex-wrap gap-6 pb-4">
          <a className="hover:text-paper" href={GITHUB}>
            GitHub
          </a>
          <a className="hover:text-paper" href={`${GITHUB}/blob/main/web/CREDITS.md`}>
            Credits &amp; licences
          </a>
          <a className="hover:text-paper" href={`${GITHUB}/blob/main/MODEL_CARD.md`}>
            Model card
          </a>
        </nav>
      </div>
    </footer>
  );
}
