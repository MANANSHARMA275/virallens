# Model card: ViralLens hook model

## What it does
Predicts a short vertical video's **hook score**: SnapUGC's engagement continuation rate (ECR), how likely a
viewer is to watch past the first 5 seconds, measured over 2,000+ viewers per video and released as a rank
among the dataset's Snapchat Spotlight videos (0-1, shown x 100).
It also gives an 80% range, the top 5 reasons (TreeSHAP), and statistics of similar training videos.

**Intended use:** a creator compares their own short videos or two edits of one video, as a research demo.
**Not for:** guarantees of reach, ranking other people's content, per-platform predictions (TikTok, Reels,
Shorts), or any decision about a person.

## Model
- **Served model ("E"):** LightGBM regression on 51 inputs: 18 hand-made video and audio features
  (cuts, motion, brightness, loudness, silence, tempo, especially in the first 3 seconds), 1 text score
  (the text model's prediction from title + description), and 32 PCA components of CLIP image
  embeddings (8 frames, 4 from the first 3 seconds). Settings: 15 leaves, at least 50 videos per leaf,
  336 trees, chosen on validation.
- **Text model (input to E):** LightGBM on 6 simple text features + TF-IDF (20k words and pairs) +
  MiniLM sentence embeddings (384), trained on 74,332 videos. Train rows of the video model get
  5-fold out-of-fold text scores.
- **80% range:** LightGBM quantile models (10% and 90%) widened by +0.034 (split-conformal on validation).
- **Reasons:** TreeSHAP (`pred_contrib`), CLIP components summed into one "visual content" reason.
- Files (not in git): `models/serving/` with `meta.json` (features, settings, metrics, git hash, date).

## Data
SnapUGC `train_data.csv` (106,192 labelled Snapchat Spotlight videos); 4,500 videos downloaded
(450 per ECR decile) from an unofficial Hugging Face mirror. Splits by a hash of the video Id,
stratified by decile. Video model: 3,136 train / 683 validation / 680 test (1 test video left out as a
near-duplicate of a validation video). See [docs/DATA_CARD.md](docs/DATA_CARD.md).

## Results (test, 95% bootstrap CIs, 1,000 resamples)

| Model | Test Spearman | Test MAE |
| --- | --- | --- |
| **E (served)** | **0.609 [0.550, 0.659]** | 0.184 [0.175, 0.195] |
| F (E + Whisper speech; not served) | 0.595 [0.538, 0.643] | 0.188 [0.178, 0.198] |
| Text only | 0.428 [0.361, 0.488] | 0.222 [0.211, 0.232] |
| Hand-made only | 0.378 [0.312, 0.439] | 0.225 [0.214, 0.236] |
| Always 0.5 | n/a | 0.254 |

- 80% range coverage on test: **82.2% [79.4%, 84.7%]** (mean width 0.70 on the 0-1 scale).
- "Too close to call" between two edits: predicted difference below **12 points**.
- **Parity** (app pipeline vs offline features, 10 validation videos): mean prediction difference 0.0047,
  max 0.022 (CLIP numeric noise between GPU batch sizes).
- **Robustness** (20 validation videos re-exported like a phone: 1080 px, H.264 High, 48 kHz audio):
  Spearman 0.991 with the originals' predictions, mean difference 0.015.

## Limits
- **Research-only data.** SnapUGC is a research dataset; licence terms limit it to research use.
- **Unofficial mirror.** About two thirds of the original Snapchat links were dead (more often for
  high-scoring videos), so the videos came from a Hugging Face mirror. A check found the 4,500 match the
  full set (mean ECR 0.497 vs 0.498), but the mirror isn't an official source.
- **Survivorship bias.** Only videos that stayed online are in the dataset.
- **Same creator across splits.** Splits are random by video, not by creator. On the 596 test videos with
  no similar training video (CLIP cosine < 0.90), Spearman is 0.581 [0.522, 0.641] vs 0.609 on all 680:
  new creators may see slightly lower accuracy.
- **No silent training videos.** Every training video had sound. Silent uploads get a warning.
- **Whisper dropped.** Speech features added only +0.008 validation Spearman, Whisper's random fallback
  made transcripts impossible to reproduce for uploads, and the Mac-only Whisper library can't run on a
  Linux server. The served model ignores what is said.
- **Test looked at twice.** F was scored on test before the parity test showed speech couldn't be
  served; E was then scored once. The switch was decided on validation numbers.
- **No per-platform scores.** The score compares with Snapchat Spotlight videos only.
- **Moderate accuracy.** A Spearman of 0.6 orders videos clearly better than chance, but one video's 80%
  range is wide (about 70 points on average).
- **Tips** come from a small local language model (llama3.2:3b) or rule-based templates; every number in
  a tip is checked against the analysis, but the advice is generic.
