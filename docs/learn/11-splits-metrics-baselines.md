# 11 — Splits, metrics and baselines

## 1. What we did
We split all 106,192 labelled videos into train (70%), validation (15%) and test (15%), with the same
mix of ECR deciles in each, and saved the assignment to `data/splits.parquet`.
We wrote one scoring function (SROCC, PLCC, MAE) with bootstrap confidence intervals, and a tracker that
logs every run to MLflow and to `results/experiments.md`. Then we scored three baselines.
Along the way we found and fixed a sneaky bug: the split put 4,466 of our 4,500 downloaded videos in train.

## 2. Why we did it
- **Three splits**: train is for learning, validation for choosing between models, and test only for the
  final report. If we chose models by test score, the test score would stop being an honest estimate.
- **One split file for everything**: the video subset uses the same assignment, so a video can never be
  "train" for one model and "test" for another.
- **Baselines**: a model is only interesting if it beats something simple. "Always 0.5" and
  "average ECR of videos with/without a title" set that bar.

## 3. How it works
**`splits.py`**
1. For each Id, compute `sha256("42:" + Id)` and turn the first 12 hex characters into a number between 0 and 1.
   The same Id always gives the same number, and the numbers look random.
2. Within each ECR decile, sort videos by that number: the lowest 70% go to train, the next 15% to val, the rest to test.
   Doing it per decile keeps every split at exactly 10% per decile.

**The bug we found.** The first version used `train_test_split(..., random_state=42)`. The download subset had been
picked with `groupby(decile).sample(450, random_state=42)`. Both shuffle each decile with the *same* random
sequence, so the subset's videos were exactly the ones the split put first, into train: 4,466 of 4,500.
With seed 7 instead, they spread 3,172 / 655 / 673. Hashing the Id makes the split independent of every
other random step. Now the 4,500 candidates split 3,136 / 683 / 681.

**`evaluate.py`**
- `evaluate(y_true, y_pred)`: SROCC = correlation of the *ranks* (main metric), PLCC = ordinary correlation,
  MAE = average absolute error. A constant prediction has no ranking, so its correlations are NaN ("n/a").
- `evaluate_with_ci(...)`: resample the rows with replacement 1,000 times, score each resample, and report the
  middle 95% of the scores as the interval.

**`tracking.py`**: `log_experiment()` writes params and metrics to MLflow (a local SQLite file in `mlruns/`, with
telemetry turned off) and appends one row to `results/experiments.md`.

**`baselines.py`**: group means are learned on train only, then applied to val and test.

| Baseline | Val SROCC | Test SROCC [95% CI] | Test MAE |
| --- | --- | --- | --- |
| always 0.5 | n/a | n/a | 0.252 |
| mean by has_title | 0.156 | 0.180 [0.165, 0.195] | 0.246 |
| mean by hashtag bucket | 0.138 | 0.170 [0.154, 0.184] | 0.247 |

## 4. New concepts
- **Train / validation / test split**: three separate groups of rows for learning, choosing and reporting. Example: 74,332 / 15,930 / 15,930 videos.
- **Stratified split**: every split gets the same mix of a key column. Example: 10% of each ECR decile in every split.
- **Hash**: a function that turns any text into a fixed, random-looking number. Example: `sha256("42:" + Id)`.
- **Data leakage**: information from the test set influencing training or choices. Example: picking a model by its test score.
- **SROCC (Spearman)**: how well the predicted order matches the true order. Example: 0.180 for the title baseline.
- **PLCC (Pearson)**: how well a straight line fits predictions vs truth. Example: close to SROCC here, because ECR is uniform.
- **MAE**: average absolute error. Example: 0.252 for "always 0.5".
- **Bootstrap confidence interval**: resample, re-score, repeat; the spread shows how much the score depends on luck. Example: [0.165, 0.195].
- **Baseline**: the simplest sensible model; anything fancier must beat it.
- **Experiment tracking (MLflow)**: a database of runs, settings and scores so nothing is forgotten.

## 5. What could go wrong, and how it's handled
| Problem | How it's handled |
| --- | --- |
| Two random steps secretly linked by the same seed | Split by hash of Id, independent of other randomness. |
| A video in two splits | One split file; checked: 0 Ids shared between splits. |
| Choosing a model by test score | Only val is used for choices; test is scored once per final model. |
| A score that's just luck | 95% bootstrap intervals on every test score. |
| Constant predictions break correlation | Returned as NaN and shown as "n/a", not as a fake 0. |
| MLflow sending data out | Telemetry disabled; the store is a local file. |

## 6. Interview questions
1. **Why three splits and not two?** Validation is used many times to choose models, so it slowly becomes "seen". Test stays untouched until the end, so its score is honest.
2. **What went wrong with `random_state=42` in two places?** Both steps drew from the same random sequence, so the subset and the train split overlapped almost perfectly. Independent randomness (here, a hash) fixes it.
3. **Why Spearman as the main metric?** ECR is itself a rank, and the product question is "which video hooks better?", which is about order.
4. **What does a bootstrap interval tell you?** How much the score would move with a slightly different test set. If two models' intervals overlap a lot, you can't claim one is better.
5. **Why can't "always 0.5" have a Spearman score?** It gives every video the same prediction, so there is no order to compare.
