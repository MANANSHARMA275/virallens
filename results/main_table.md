# Main results: all 106,192 labelled videos (text and metadata only)

Test set: 15,930 videos (15%, stratified by ECR decile, never used for choosing).
Every model was chosen on the validation set (15,930 videos); test was scored once per final model.
Brackets are 95% bootstrap confidence intervals (1,000 resamples of the test set).

| Model | Features | Val SROCC | Test SROCC [95% CI] | Test PLCC [95% CI] | Test MAE [95% CI] |
| --- | --- | --- | --- | --- | --- |
| Always 0.5 | none | n/a | n/a | n/a | 0.252 [0.249, 0.254] |
| Mean ECR by has_title | has_title | 0.156 | 0.180 [0.165, 0.195] | 0.180 [0.165, 0.195] | 0.246 [0.244, 0.248] |
| Mean ECR by hashtag bucket | hashtag bucket | 0.138 | 0.170 [0.154, 0.184] | 0.169 [0.154, 0.184] | 0.247 [0.245, 0.249] |
| **LightGBM** (lr 0.02, retrained 5 Dec) | 6 simple + TF-IDF (20k) + MiniLM (384) | 0.374 | **0.383 [0.369, 0.396]** | 0.401 [0.387, 0.413] | 0.223 [0.221, 0.225] |
| ~~LightGBM with link domain~~ (superseded) | 7 simple incl. `is_bolt_domain` + TF-IDF + MiniLM | 0.388 | 0.394 [0.381, 0.407] | 0.410 [0.397, 0.423] | 0.221 [0.219, 0.223] |

The superseded row used `is_bolt_domain` (which server the dataset hosted the file on). An uploaded video has no
link, so the app could never compute it: removed in the train/serve skew audit (DECISIONS.md).

**80% prediction range** (LightGBM quantile models at 10% and 90%): covers 77.2% [76.6%, 77.9%] of test videos
(target 80%), with an average width of 0.70 on the 0-1 scale.

## Honest notes
- **LightGBM roughly doubles the best baseline** (0.383 vs 0.180), and the intervals don't come close to overlapping,
  so the gain is real, not luck.
- **But 0.39 is a moderate correlation.** Text alone ranks videos clearly better than chance, yet it can't tell you
  much about any single video. The 80% range is 0.70 wide; with no information at all it would be 0.80 wide
  (ECR is uniform), so the model narrows the plausible range only a little.
- **Coverage is slightly low (77% vs 80%)**: the quantile models are a little over-confident. A calibration step on
  the validation set (e.g. conformal adjustment) would widen the range to reach 80%.
- **Features beat tuning.** Adding TF-IDF and MiniLM to simple features moved val SROCC from 0.256 to 0.382; the best
  of 9 setting changes added only 0.006, about the size of the noise.
- **What drives predictions (SHAP):** the MiniLM text embedding dominates; then TF-IDF words, title word count, and the
  `bolt-gcdn` link domain (in the superseded model). The domain reflects hosting, not the video, so it was removed.
- **35% of videos have no text at all.** For those, the text model knows nothing, so their predictions sit at the
  group average; the video models (results/final_table.md) are what can tell them apart.
- Val (0.374) and test (0.383) agree; nothing suggests leakage (Ids don't overlap across splits, and every learned
  transformation is fit on train only).

Sources: `results/baselines.json`, `results/text_model.json`, `results/lgbm_best.json` (superseded), `results/quantile_coverage.json`, `results/experiments.md`.
