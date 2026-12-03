# 02 — Bias check and the data card

## 1. What we did
We checked whether missing videos could make our 4,500-video subset unrepresentative, in two ways:
(a) how often Snapchat links were dead in each ECR decile (from the 200-link test), and
(b) whether the ECR of the videos we actually downloaded matches the full training set.
Then we wrote `docs/DATA_CARD.md`, a one-page description of the data: source, columns, what ECR means,
missing values, the download, the bias check, and the license.

## 2. Why we did it
A model can only be as fair as its data. If the videos we can get are not like the videos we can't, every number we
report later is about a skewed sample. A data card makes the facts about the data easy to find for anyone who uses it,
including us in three months.

## 3. How it works (`src/virallens/data/bias_check.py`)
1. **`snapchat_deaths()`** reads the Snapchat download log, skips the first 20 rows (the unbalanced first test),
   joins ECR deciles, and counts dead links per decile.
2. **`subset_vs_full()`** finds the Ids we have on disk, and compares their ECR with all 106,192 videos:
   mean, median, spread, percentiles, share of zeros, share per decile.
3. **`ks_distance()`** computes the Kolmogorov-Smirnov distance: for every ECR value x, compare "share of videos below x"
   in the two groups; the biggest gap is the distance. We compare it with `1.36 / sqrt(n)`, the gap you'd see by
   chance 5% of the time for a random sample of n videos.
4. Afterwards we also compared properties we did *not* sample on (title, description, hashtags, domain).

**Results**
- (a) Dead links: 60% in decile 0, rising to 90% in decile 9. Working links averaged ECR 0.422, dead ones 0.535.
- (b) Subset vs full: mean 0.497 vs 0.498, KS distance 0.005 (chance level 0.020). Title, description, hashtag and
  domain shares also match within 1 percentage point.
- Conclusion: surviving Snapchat links would have been biased against strong hooks; our mirror-based subset isn't.

## 4. New concepts
- **Bias (sampling bias)**: the sample differs from the population in a way that matters. Example: dead links hit high-ECR videos more.
- **Survivorship bias**: only looking at what "survived". Example: building the dataset from working links only.
- **Distribution**: how values are spread out. Example: ECR is flat from 0 to 1.
- **Percentile**: the value below which a given share falls. Example: p95 of ECR is 0.951 in both groups.
- **KS distance**: the biggest gap between two cumulative distributions. Example: 0.005.
- **Data card**: a short, standard description of a dataset. Example: `docs/DATA_CARD.md`.
- **Representative sample**: a sample that looks like the whole on the things that matter. Example: our 4,500 videos.

## 5. What could go wrong
| Problem | How it's handled |
| --- | --- |
| Small test (20 links per decile) gives noisy per-decile rates | We report the overall trend and the ok/dead mean ECR, not single deciles. |
| Matching ECR proves little, because we sampled by ECR | We also compared properties we didn't sample on. |
| Comparing to the wrong reference | The reference is all 106,192 labelled videos. |
| Overclaiming from "no difference" | We compare the gap with what chance alone would produce. |

## 6. Interview questions
1. **How can missing data bias a dataset?** If whether data is missing depends on the label (here, high-ECR videos losing their links more often), the remaining data no longer represents the whole.
2. **Why isn't "subset mean equals full mean" enough?** Two very different distributions can share a mean; compare percentiles or use a KS test, and check other columns too.
3. **What does a KS distance of 0.005 tell you?** The two cumulative distributions never differ by more than half a percentage point, far less than chance would produce for 4,500 videos.
4. **Why compare columns you didn't sample on?** Stratifying on ECR makes ECR match by construction; other columns are the real test of representativeness.
5. **What belongs in a data card?** Source, license, columns and meaning, size, missing values, how it was collected or filtered, known biases and limitations.
