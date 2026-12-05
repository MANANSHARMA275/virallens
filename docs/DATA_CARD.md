# Data card: SnapUGC (as used in ViralLens)

## Source
- **Dataset**: SnapUGC, short user-generated Snapchat videos with an engagement label.
  Files received as `train_data.csv` and `val_data.csv` (from a video-engagement challenge).
- **Videos**: the `Download_link` column points at Snapchat CDN servers. About two thirds of those links are dead (HTTP 404).
  We therefore download from an unofficial Hugging Face mirror (`tcm03/SnapUGC`, `_0` .. `_3`), which holds every
  training video. Spot checks showed mirror files identical to the originals (same duration, resolution, fps and size).
- **License**: none stated for the original dataset. The mirror's repo says apache-2.0, but it is a third-party
  re-upload, so that label can't grant rights the original doesn't. **Treat as research use only.**

## Files and columns
| File | Rows | Columns |
| --- | --- | --- |
| `train_data.csv` | 106,192 | Id, Title, Description, Download_link, ECR |
| `val_data.csv` | 6,000 | Id, Title, Description, Download_link (no ECR) |

- **Id**: 32-character hex string; unique in both files; no Id appears in both. Always read as text.
- **Title / Description**: free text written by the creator. The `#` signs were removed (each replaced by a space),
  and emojis appear as words ("red heart"). Treated as private: never shown in outputs.
- **Download_link**: Snapchat CDN URL. Two servers: `cf-st.sc-cdn.net` (94.4%) and `bolt-gcdn.sc-cdn.net` (5.6%).
- **ECR**: the label (see below). Only in train. `val_data.csv` therefore can't be used for testing; all testing
  uses held-out parts of train.

## What ECR means
- ECR (engagement continuation rate) is the "hook score": the probability that a viewer watches past the first
  **5 seconds**, measured over 2,000+ viewers per video (SnapUGC paper, arXiv 2410.00289).
- It is **rank-normalised to 0-1**, not a raw share of viewers:
  - the distribution is flat: each tenth of the range holds about 10% of videos (largest gap from uniform 8.8% of a 0.05 band);
  - every value is a whole number divided by **127,775**, i.e. a rank among ~127,775 videos
    (more than the 106,192 in train, so the hidden challenge test set was probably ranked together with it);
  - there are **ties**: 104,375 distinct values for 106,192 videos, e.g. 45 videos share the top value;
  - **544 videos (0.51%) are exactly 0**, the largest tie. These may be real "nobody stayed" cases or missing data stored as 0.
- Consequences: 0.5 is the average video; Spearman correlation (SROCC) is the natural metric.

## Missing values (train)
| Column | Missing | Note |
| --- | --- | --- |
| Title | 66,451 (62.6%) | includes 3 titles that were only spaces |
| Description | 60,914 (57.4%) | |
| Both empty | 35.3% | these videos have no text at all |
| Download_link, ECR, Id | 0 | |

## Video subset (4,500 videos)
- **Selection**: 450 random videos from each ECR decile (seed 42), so every hook level is equally represented.
- **Download**: 4,500 / 4,500 obtained (69 from Snapchat links during testing, 4,431 from the mirror), 0 failures, 6.47 GB.
- **Metadata**: all 4,500 readable by ffprobe; 99.8% vertical; 5.0-73.8 s long (median 9.6 s); all have an audio track;
  mostly 480x852 at 30 fps, about 1 MB each.

## Bias check
**(a) Dead Snapchat links are biased.** In a test of 200 links (20 per decile), 67.5% were dead, and the
higher the ECR, the more likely the link was dead:

| ECR decile | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dead links | 60% | 65% | 60% | 55% | 70% | 45% | 75% | 80% | 75% | **90%** |

Videos with working links averaged ECR 0.422 (median 0.414); dead ones 0.535 (median 0.542).
A subset built from surviving links would have under-represented strong hooks (survivorship bias).
This is why we use the mirror. (20 links per decile is a small sample, so single deciles are noisy; the overall
trend is clear.)

**(b) Our subset matches the full training set.**

| | Full train | Subset |
| --- | --- | --- |
| Videos | 106,192 | 4,500 |
| Mean ECR | 0.498 | 0.497 |
| Median ECR | 0.497 | 0.497 |
| Std | 0.290 | 0.290 |
| p5 / p25 / p75 / p95 | 0.046 / 0.246 / 0.748 / 0.951 | 0.045 / 0.247 / 0.746 / 0.951 |
| ECR exactly 0 | 0.51% | 0.47% |
| Each decile | 10% | 10% (by design) |

The Kolmogorov-Smirnov distance between the two ECR distributions is **0.005**, well under the 0.020 you'd expect
from chance alone for 4,500 videos. Properties we did *not* stratify on also match (subset vs rest of train):
has a title 36.8% vs 37.5%, has a description 42.7% vs 42.6%, mean hashtags 1.19 vs 1.20, bolt-gcdn share 5.5% vs 5.6%.
**Conclusion: the subset is representative; dead links don't bias it, because we didn't depend on them.**

## Splits
All 106,192 train Ids are split 70 / 15 / 15 (train / val / test) by a hash of the Id, stratified by ECR decile
(`data/splits.parquet`). The video subset uses the same assignment: 3,136 / 683 / 681.

Near-duplicate check (CLIP cosine > 0.97 between videos): 7 pairs, 1 across splits (validation-test). The test
member is left out of every evaluation (`load_splits()`), so test is 15,929 overall and 680 for videos.
Pairs at cosine 0.90-0.97 are usually the same creator with a different video: 84 of 680 test videos have such
a training look-alike, and without them test Spearman is 0.581 instead of 0.609.

## Known limitations
- Snapchat only, short vertical clips of 5 s or more: results may not transfer to other platforms or formats.
- ECR is a rank, so predictions say "better or worse than other videos", not "x% of people stayed".
- The 544 zero-ECR videos might be data errors.
- Text is often missing (35% of videos have none); text-only models can't say much about those videos.
- The video source is an unofficial mirror; we verified only a few files byte-for-byte in properties.
- Hosting and encoding columns are not model features: the link domain (which server hosted the file) and the
  frame rate were removed in the train/serve skew audit (5 Dec), because an uploaded video has neither.
- Every video in the subset has an audio track (no silent training videos).
- Whisper transcripts (computed for all 4,500 videos) are not reproducible: on about 38% of videos Whisper fell
  back to random sampling. They stay in the research ablation (row F) but are not used by the app.
