# Experiment log

Every experiment, in order. Models are chosen on **validation** SROCC; test SROCC is filled in
only for final models (with a 95% bootstrap interval).

| Date | Name | Model | Feature group | Val SROCC | Test SROCC [95% CI] | Takeaway |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-03 | constant_0.5 | baseline | none | n/a | n/a | No ranking at all (SROCC undefined); MAE about 0.25 is the floor to beat. |
| 2026-12-03 | mean_by_title | baseline | has_title | 0.156 | 0.180 [0.165, 0.195] | One yes/no fact already ranks videos better than chance. |
| 2026-12-03 | mean_by_hashtag | baseline | hashtag_bucket | 0.138 | 0.170 [0.154, 0.184] | Five hashtag buckets: a slightly finer version of the title signal. |
| 2026-12-03 | lgbm_tabular | lightgbm | tabular | 0.256 | - | Reference run for this round. |
| 2026-12-03 | lgbm_tabular+tfidf | lightgbm | tabular+tfidf | 0.348 | - | +0.0917 val SROCC vs reference (better). |
| 2026-12-03 | lgbm_tabular+minilm | lightgbm | tabular+minilm | 0.367 | - | +0.1111 val SROCC vs reference (better). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm | lightgbm | tabular+tfidf+minilm | 0.382 | - | +0.1259 val SROCC vs reference (better). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / leaves=15 | lightgbm | tabular+tfidf+minilm | 0.384 | - | +0.0025 val SROCC vs reference (better). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / leaves=63 | lightgbm | tabular+tfidf+minilm | 0.383 | - | +0.0017 val SROCC vs reference (about the same). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / lr=0.02 | lightgbm | tabular+tfidf+minilm | 0.388 | - | +0.0065 val SROCC vs reference (better). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / min_child=200 | lightgbm | tabular+tfidf+minilm | 0.378 | - | -0.0039 val SROCC vs reference (worse). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / feature_frac=0.5 | lightgbm | tabular+tfidf+minilm | 0.383 | - | +0.0014 val SROCC vs reference (about the same). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / l2=10 | lightgbm | tabular+tfidf+minilm | 0.382 | - | +0.0003 val SROCC vs reference (about the same). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / objective=xentropy | lightgbm | tabular+tfidf+minilm | 0.383 | - | +0.0010 val SROCC vs reference (about the same). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / objective=huber | lightgbm | tabular+tfidf+minilm | 0.383 | - | +0.0016 val SROCC vs reference (about the same). |
| 2026-12-03 | lgbm_tabular+tfidf+minilm / tfidf=5k | lightgbm | tabular+tfidf+minilm | 0.381 | - | -0.0002 val SROCC vs reference (about the same). |
| 2026-12-03 | FINAL lgbm_tabular+tfidf+minilm / lr=0.02 | lightgbm | tabular+tfidf+minilm | 0.388 | 0.394 [0.381, 0.407] | Chosen on val SROCC; test scored once. |
| 2026-12-03 | quantile 10/90 lgbm_tabular+tfidf+minilm|lr=0.02 | lightgbm quantile | tabular+tfidf+minilm | n/a | - | 80% range covers 77.2% of test videos (target 80%), mean width 0.70. |

<!-- phase-e -->

# Phase E: which inputs predict a hook? (video subset)

Same videos for every row: 3,136 train / 683 val / 680 test (near-duplicate drops applied). Rows are compared on **validation**; test was scored once, at the end, for three models only.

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
