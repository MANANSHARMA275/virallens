# 13 — SHAP explanations and 80% prediction ranges

## 1. What we did
For the best LightGBM text model we (a) measured which features move its predictions most, using SHAP values, and
(b) trained two extra "quantile" models that predict a low (10th percentile) and a high (90th percentile) ECR for each
video, giving an 80% range. On test, the range contains the true ECR for 77.2% [76.6%, 77.9%] of videos, slightly under
the 80% target, and is 0.70 wide on average. Results are in `results/main_table.md`, `results/shap_summary.md/.png`
and `results/quantile_coverage.json`.

## 2. Why we did it
A single number ("this video: 0.61") hides two important things: *why* the model thinks so, and *how sure* it is.
SHAP answers the first; a prediction range answers the second. Both matter before anyone trusts the model.

## 3. How it works (`src/virallens/models/explain_lgbm.py`)
1. Load the winning settings from `results/lgbm_best.json` and retrain the same model (same data, same seed).
2. **SHAP**: `model.predict(X, pred_contrib=True)` makes LightGBM return, for each video, how much each feature pushed
   the prediction up or down from the average (TreeSHAP, built in). We take 3,000 validation videos, average the
   *absolute* pushes per feature ("mean |SHAP|"), and also sum them per feature group.
3. **Quantile models**: the same model with `objective="quantile"`. With `alpha=0.1` the loss punishes predictions that are
   too high 9 times less than too low, so the model learns the value 10% of similar videos fall below; `alpha=0.9` the reverse.
   The pair gives an 80% range. If the two models ever cross, we sort them.
4. **Coverage**: the share of test videos whose true ECR falls inside their range, with a bootstrap interval.

**Results**
- SHAP by group: MiniLM embedding 0.374, TF-IDF 0.045, title word count 0.015, bolt domain 0.011, others below 0.005.
  Caveat: a group's number is a *sum* over its features, so the 384-number MiniLM group is flattered relative to single
  features. `has_title` is near 0 because the embedding already says "no text" (all zeros).
- Range: 77.2% coverage (target 80%), width 0.70. With no information, an 80% range for a uniform 0-1 score is 0.80 wide,
  so the model narrows it only a little: text tells us something, but not much, about any single video.

## 4. New concepts
- **SHAP value**: how much one feature pushed one prediction away from the average prediction. Example: a long title pushes ECR up.
- **Mean |SHAP|**: the average size of those pushes, ignoring direction; a measure of importance. Example: title_word_count 0.015.
- **TreeSHAP**: a fast, exact way to compute SHAP for tree models. Example: LightGBM's `pred_contrib=True`.
- **Quantile regression**: predicting a percentile instead of the average. Example: the 10th and 90th percentile of ECR.
- **Prediction interval / range**: a range that should contain the true value a given share of the time. Example: 80%.
- **Coverage**: how often the range actually contains the truth. Example: 77.2%.
- **Calibration**: making stated confidence match reality. Example: widening the range until it covers 80% on validation.

## 5. What could go wrong
| Problem | How it's handled |
| --- | --- |
| Reading SHAP as cause | SHAP explains the *model*, not the world: "the model uses X", not "X causes engagement". |
| Many small features look unimportant | Also summed per group (with the caveat that sums flatter big groups). |
| Embedding dimensions have no meaning (txt_319?) | Reported as a group; single dimensions aren't interpreted. |
| Low and high predictions cross | Each pair is sorted. |
| A range that's wrong more often than it says | Coverage measured on test, with an interval; under-coverage reported, with a fix suggested. |

## 6. Interview questions
1. **What does a SHAP value tell you?** How much a feature moved a specific prediction away from the average prediction, in the target's units.
2. **Does high SHAP importance mean a feature causes higher engagement?** No. It means the model relies on it; the feature could be a proxy (like the link server).
3. **How does quantile regression produce a 10th percentile?** Its loss penalises over- and under-predictions unequally (0.9 vs 0.1), so the best constant is the 10th percentile of similar cases.
4. **Your 80% range covers 77%. What would you do?** Calibrate on validation: find how much to widen the range so it covers 80% there (conformal prediction), then check on test.
5. **Why is a 0.70-wide range still informative?** It's narrower than the 0.80 you'd need with no information, and it varies by video, so it flags which predictions are more certain.
