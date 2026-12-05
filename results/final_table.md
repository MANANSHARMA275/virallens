# Phase E: which inputs predict a hook? (video subset)

Same videos for every row: 3,136 train / 683 val / 680 test (near-duplicate drops applied). Rows are compared on **validation**; test was scored once, at the end, for three models only.

| Row | Inputs | Val Spearman | Val PLCC | Val MAE | Settings |
| --- | --- | --- | --- | --- | --- |
| A | Always 0.5 | n/a | n/a | 0.261 |  |
| B | Text only (title + description) | 0.389 | 0.406 | 0.231 |  |
| C | Hand-made video + audio | 0.381 | 0.389 | 0.234 | {'num_leaves': 7, 'min_child_samples': 50} |
| D | + text score | 0.487 | 0.492 | 0.216 | {'num_leaves': 15, 'min_child_samples': 50} |
| E | + CLIP (what it looks like) | 0.590 | 0.593 | 0.195 | {'num_leaves': 15, 'min_child_samples': 50} |
| **F** | **+ Whisper (what is said)** | 0.598 | 0.600 | 0.196 | {'num_leaves': 7, 'min_child_samples': 50} |
| G | PyTorch fusion (all inputs) | 0.555 | 0.564 | 0.200 | {'hidden': 64, 'dropout': 0.3, 'lr': 0.001} |

**Chosen: F (+ Whisper (what is said))**: best validation Spearman.

## Test (scored once)

| Model | Spearman [95% CI] | PLCC [95% CI] | MAE [95% CI] |
| --- | --- | --- | --- |
| **Chosen (F)** | 0.595 [0.538, 0.643] | 0.597 [0.542, 0.644] | 0.188 [0.178, 0.198] |
| Text only | 0.428 [0.361, 0.488] | 0.429 [0.364, 0.490] | 0.222 [0.211, 0.232] |
| Hand-made video + audio only | 0.378 [0.312, 0.439] | 0.396 [0.333, 0.457] | 0.225 [0.214, 0.236] |
| Always 0.5 | n/a | n/a | 0.254 |

**80% range:** quantile models + conformal widening (+0.033) on val. Test coverage 76.2% before -> **82.5% [79.8%, 85.1%]** after; mean width 0.68.

**Too close to call:** below **11 points** of predicted difference. Method: all 232,893 pairs of val videos, grouped by predicted difference (1-point bins, at least 300 pairs each); the threshold is where every larger bin orders pairs correctly at least 65% of the time.

**Same-creator check:** test Spearman 0.595 on all 680 test videos vs 0.569 [0.510, 0.628] on the 596 whose nearest train video has CLIP cosine < 0.9 (drop +0.027).
