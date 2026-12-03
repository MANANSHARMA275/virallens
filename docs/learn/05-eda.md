# 05 — Exploratory data analysis (EDA)

## 1. What we did
We built `notebooks/02_eda.ipynb`: charts of the ECR distribution, ECR against simple text features
(title, description, title length, hashtags, link domain) for all 106,192 videos, ECR against video properties
(duration, orientation, audio) for the 4,500 downloaded videos, and the Spearman correlation of each simple feature
with ECR. It ends with 5 findings, each backed by a number and labelled "hint, not proof" where it's only correlation.

## 2. Why we did it
Before building models, you want to know which signals exist and how strong they are. EDA sets expectations
("text features give correlations around 0.15-0.18") and catches surprises early (the link-domain effect).
It also guards against fooling yourself later: if a model scores far above what the simple signals suggest, look for a leak.

## 3. How it works
1. Load only the needed columns from the Parquet files (never the raw text itself), join the video metadata.
2. `mean_ecr_bars()` draws one bar per group with the mean ECR, the group size `n` under each label, and a dashed
   line at 0.5 (the average video, since ECR is a rank). One colour, one axis per chart.
3. Numbers are put into **buckets** (title length: none, 1-20, 21-50, 51-100, 101+) so groups can be compared.
4. `spearman_table()` computes Spearman correlation for each feature and a rough noise level, 2/√n.
   Features with a single value (here `has_audio`: every video has audio) are skipped, since they can't rank anything.
5. A "key numbers" cell gathers every number the findings use.

**The findings, in one line each**
1. ECR is a uniform rank (each 0.05 band within 8.8% of the expected 5,310 videos).
2. Videos with a title average 0.562 vs 0.459 without; title length Spearman +0.176.
3. 2-3 hashtags: 0.573 vs 0.468 for none (Spearman +0.150), overlapping with "has text".
4. `bolt-gcdn` videos average 0.364 vs 0.505; only 2.7% reach the top decile.
5. Video properties are weak: duration Spearman +0.010; only 45 s+ videos stand out (0.562); non-30-fps videos score lower.

## 4. New concepts
- **EDA**: looking at data with summaries and charts before modelling. Example: this notebook.
- **Bucketing (binning)**: grouping a number into ranges. Example: hashtag buckets 0, 1, 2-3, 4-6, 7+.
- **Spearman correlation**: how well two columns' rank orders agree, from -1 to +1. Example: title length +0.176.
- **Noise level 2/√n**: a rough size below which a correlation could be chance. Example: 0.006 for 106k videos.
- **Confounding**: a hidden third factor that drives both things. Example: careful creators might write titles *and* make better videos.
- **Correlation vs causation**: two things moving together doesn't mean one causes the other. Example: the link server can't cause a better hook.
- **Reference line**: a line that shows the "nothing special" level. Example: ECR 0.5.

## 5. What could go wrong
| Problem | How it's handled |
| --- | --- |
| Small groups look extreme by chance | `n` shown under every bar; noise level for every correlation; a 95% interval for the 45 s+ group. |
| Reading correlation as cause | Every finding says "hint, not proof". |
| A constant column breaks correlation | Skipped with a printed note. |
| Leaking private text into outputs | Only counts, means and charts; text columns aren't even loaded. |
| Misleading charts | One measure per chart, axes from 0, the same y-range across panels. |

## 6. Interview questions
1. **What is EDA for, before modelling?** To learn what signals exist, how big they are, and what looks wrong, so you choose features and spot leaks.
2. **A feature has Spearman 0.01 on 4,500 rows. Is it useless?** Linearly/monotonically, yes (below the ~0.03 noise level), but a non-monotonic effect can hide: here only the longest videos differ.
3. **Why say "hint, not proof"?** The data is observational: a third factor (e.g. creator skill) could explain both the feature and the score.
4. **Why is the link server's effect suspicious?** A server can't make a video more engaging; the effect likely reflects how or when videos were uploaded, which could also mean it won't hold on new data.
5. **How do you decide if a difference between groups is real?** Look at group sizes and a confidence interval (e.g. bootstrap), not just the means.
