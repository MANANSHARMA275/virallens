# Phase E: which inputs predict a hook? (video subset)

Same videos for every row: 3,136 train / 683 val / 680 test (near-duplicate drops applied). Rows are compared on **validation**; test was scored at the end, for three models only.

> Test was looked at twice for the chosen row: first for F (+ Whisper): 0.595 [0.538, 0.643]. The parity
> test then showed speech can't be computed the same way in the app, so E was served (DECISIONS.md),
> decided on validation numbers; E was then scored once on test (below).

| Row | Inputs | Val Spearman | Val PLCC | Val MAE | Settings |
| --- | --- | --- | --- | --- | --- |
| A | Always 0.5 | n/a | n/a | 0.261 |  |
| B | Text only (title + description) | 0.389 | 0.406 | 0.231 |  |
| C | Hand-made video + audio | 0.381 | 0.389 | 0.234 | {'num_leaves': 7, 'min_child_samples': 50} |
| D | + text score | 0.487 | 0.492 | 0.216 | {'num_leaves': 15, 'min_child_samples': 50} |
| **E** | **+ CLIP (what it looks like)** | 0.590 | 0.593 | 0.195 | {'num_leaves': 15, 'min_child_samples': 50} |
| F | + Whisper (what is said) | 0.598 | 0.600 | 0.196 | {'num_leaves': 7, 'min_child_samples': 50} |
| G | PyTorch fusion (all inputs) | 0.555 | 0.564 | 0.200 | {'hidden': 64, 'dropout': 0.3, 'lr': 0.001} |

**Chosen: E (+ CLIP (what it looks like))**: F (+ Whisper) beat E by only +0.0079 (< 0.01), and speech can't be computed the same way in the app (random Whisper fallback; no Whisper on Linux).

## Test (scored once)

| Model | Spearman [95% CI] | PLCC [95% CI] | MAE [95% CI] |
| --- | --- | --- | --- |
| **Chosen (E)** | 0.609 [0.550, 0.659] | 0.613 [0.554, 0.661] | 0.184 [0.175, 0.195] |
| Text only | 0.428 [0.361, 0.488] | 0.429 [0.364, 0.490] | 0.222 [0.211, 0.232] |
| Hand-made video + audio only | 0.378 [0.312, 0.439] | 0.396 [0.333, 0.457] | 0.225 [0.214, 0.236] |
| Always 0.5 | n/a | n/a | 0.254 |

**80% range:** quantile models + conformal widening (+0.034) on val. Test coverage 75.1% before -> **82.2% [79.4%, 84.7%]** after; mean width 0.70.

**Too close to call:** below **12 points** of predicted difference. Method: all 232,893 pairs of val videos, grouped by predicted difference (1-point bins, at least 300 pairs each); the threshold is where every larger bin orders pairs correctly at least 65% of the time.

**Same-creator check:** test Spearman 0.609 on all 680 test videos vs 0.581 [0.522, 0.641] on the 596 whose nearest train video has CLIP cosine < 0.9 (drop +0.028).
