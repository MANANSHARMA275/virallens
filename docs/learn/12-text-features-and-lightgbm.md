# 12 — Text features and LightGBM (all 106k videos)

## 1. What we did
We turned each video's title and description into numbers in three ways (7 simple features, TF-IDF word weights,
and a 384-number MiniLM sentence embedding), and trained LightGBM to predict ECR on all 106,192 labelled videos.
We ran 13 experiments, changing one thing at a time, all logged to MLflow and `results/experiments.md`, picked the
winner by **validation** SROCC, and scored it on **test** once:
**test SROCC 0.394 [95% CI 0.381, 0.407]**, PLCC 0.410, MAE 0.221. The best baseline was 0.180.

## 2. Why we did it
Text is available for every video without downloading anything, so it's the cheapest strong signal and a good first model.
LightGBM is a fast, accurate default for tabular data, handles sparse TF-IDF columns directly, and needs little tuning.

## 3. How it works
**Features** (`src/virallens/features/`)
- `tabular.py`: has_title, has_description, title and description length, title word count, hashtag count,
  `is_bolt_domain`.
- `text.py`:
  - `combined_text()` makes "title. description" (empty when both are missing).
  - `fit_tfidf()` learns a vocabulary of up to 20,000 words and word pairs **on the train split only**
    (words in fewer than 5 videos are dropped).
  - `embed()` runs all-MiniLM-L6-v2 on Apple's GPU (MPS) in batches of 256. Empty texts get all zeros instead of a
    made-up vector. 72,681 texts took 193 s.

**Training** (`src/virallens/models/train_lgbm.py`)
1. `Matrices` builds the feature matrix for each split and caches TF-IDF so 13 runs don't refit it.
   Blocks are stacked as a sparse matrix (most TF-IDF values are 0).
2. `train_one()` trains on train, watches the validation loss, and stops 100 rounds after it last improved
   (**early stopping**), keeping the best round.
3. Round 1 compares feature sets; round 2 changes one setting at a time from the best one.
4. The winner is the run with the best **validation** SROCC. Only then is it scored on test, with a bootstrap interval.

| Run | Val SROCC |
| --- | --- |
| simple features only | 0.256 |
| + TF-IDF | 0.348 |
| + MiniLM | 0.367 |
| + TF-IDF + MiniLM | 0.382 |
| ... num_leaves 15 / 63 | 0.384 / 0.383 |
| ... **learning rate 0.02 (winner)** | **0.388** |
| ... min_child_samples 200, feature_fraction 0.5, L2 = 10 | 0.378 / 0.383 / 0.382 |
| ... cross-entropy / Huber loss | 0.383 / 0.383 |
| ... TF-IDF 5k words | 0.381 |

**Lessons from the table.** Features mattered far more than settings: adding text representations moved val SROCC
by +0.13, while every setting change moved it by less than ±0.01. Those small differences are about the size of the
noise (the val set's bootstrap interval is about ±0.013), so the "winner" is only slightly better than its neighbours,
and picking the best of 13 on val makes the val score a bit optimistic. The test score (0.394) is the honest number,
and it agrees with val.

## 4. New concepts
- **TF-IDF**: one number per word, high when a word is frequent in this text but rare overall. Example: 20,000 words and pairs.
- **n-gram**: a sequence of n words. Example: `ngram_range=(1, 2)` keeps single words and pairs like "red heart".
- **Sentence embedding**: a list of numbers capturing a text's meaning; similar texts get similar lists. Example: MiniLM's 384 numbers.
- **Sparse matrix**: stores only the non-zero values. Example: TF-IDF, where each text uses a few of 20,000 words.
- **Gradient boosting (LightGBM)**: many small decision trees, each fixing the previous ones' errors.
- **Early stopping**: stop adding trees when the validation score stops improving. Example: 100 rounds of patience.
- **Learning rate**: how much each new tree counts. Smaller = slower but often better. Example: 0.02 won.
- **num_leaves / min_child_samples**: how complex each tree may be / how many videos a leaf needs.
- **Ablation**: remove or add one part to see what it's worth. Example: + TF-IDF = +0.09.
- **Fit on train only**: learn vocabularies, scalers, PCA, etc. from training rows, to avoid leaking val/test information.

## 5. What could go wrong, and how it's handled
| Problem | How it's handled |
| --- | --- |
| TF-IDF vocabulary learned from test text | `fit_tfidf` sees train text only. |
| Choosing by test score | Winner chosen on val; test scored once. |
| Overfitting | Early stopping, bagging, feature_fraction, min_child_samples, L2. |
| Over-reading tiny tuning gains | Compared with the val noise level (about ±0.013). |
| LightGBM rejecting feature names | Words are cleaned into safe names (`tfidf_<n>_<word>`). |
| Memory on 8 GB | Sparse matrices, cached once, freed between runs; MiniLM freed after embedding. |
| Empty texts getting meaningless embeddings | Empty texts get zeros and a `has_text` flag. |

## 6. Interview questions
1. **Why fit TF-IDF only on training data?** Its vocabulary and word weights are learned statistics; fitting them on val/test text would leak information about those sets.
2. **Your tuning changed SROCC by 0.006. Is that real?** Probably not distinguishable from noise: the val interval is about ±0.013. Feature changes (+0.13) clearly were.
3. **Why might MiniLM beat TF-IDF?** It knows that different words can mean similar things ("puppy", "dog"), while TF-IDF only matches exact words; combined, they still add up.
4. **What does early stopping protect against?** Adding trees that fit training noise; it stops when validation stops improving.
5. **Why does picking the best of 13 runs on val bias the val score?** Some of the winner's advantage is luck on that particular val set; a fresh test set removes that luck, which is why we report test.
