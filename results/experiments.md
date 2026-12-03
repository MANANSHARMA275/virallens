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
