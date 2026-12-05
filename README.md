# ViralLens

**Upload a short vertical video and see how well its first seconds hold viewers, compared with
thousands of real Snapchat Spotlight videos, with the reasons and an honest range.**

ViralLens predicts a video's *hook score*: how likely a viewer is to watch past the first 5 seconds
(ECR, the engagement continuation rate in the SnapUGC dataset, given as a rank among its videos). It shows the score as "better than about X% of short videos in
our dataset", an 80% range, the top 5 reasons in plain words, statistics of similar training videos,
and three tips. You can also compare two edits of the same video.

> A research demo, not a guarantee. It was trained on Snapchat Spotlight videos only; it gives no
> per-platform score (TikTok, Reels, Shorts).

![The home page: the made-up countdown clip on a 3D phone, with its first 5 seconds on a timeline](docs/screenshots/home.png)

| A real analysis | Compare two edits | Phone |
| --- | --- | --- |
| ![Analysis: score with its 80% range, timeline with the first cut and silent stretches, reasons](docs/screenshots/analyze-result.png) | ![Compare: one playhead through both edits and a verdict by the 12-point rule](docs/screenshots/compare-result.png) | ![Phone analysis](docs/screenshots/mobile-analyze-result.png) |

![The research write-up: the ablation, with the app's model highlighted](docs/screenshots/research-ablation.png)

*All screenshots are from the real app and model (6 Dec 2026). Every clip in them is made up (a coded
countdown and a plain colour clip), never a dataset video. Remake them with `web/scripts/screenshots.js`.*

## Results

All numbers are on held-out **test** videos the model never saw while being built, with 95% bootstrap
confidence intervals (1,000 resamples). Choices were made on the validation set.

**Video model** (4,500 downloaded videos: 3,136 train / 683 val / 680 test). Each row adds one kind of
input to the row above; every row uses the same videos. The model was chosen on **validation**; the
test column was filled in afterwards for the report.

| Row | Inputs | Val Spearman [95% CI] | Test Spearman [95% CI] | Test MAE [95% CI] |
| --- | --- | --- | --- | --- |
| A | Always 0.5 | n/a | n/a | 0.254 |
| B | Text only (title + description) | 0.389 [0.321, 0.453] | 0.428 [0.361, 0.488] | 0.222 [0.211, 0.232] |
| C | Hand-made video + audio | 0.381 [0.313, 0.447] | 0.378 [0.312, 0.439] | 0.225 [0.214, 0.236] |
| D | + text score | 0.487 [0.424, 0.542] | 0.508 [0.446, 0.564] | 0.206 [0.196, 0.217] |
| **E (served)** | + CLIP (what it looks like) | 0.590 [0.534, 0.642] | 0.609 [0.550, 0.659] | 0.184 [0.175, 0.195] |
| F | + Whisper (what is said) | 0.598 [0.543, 0.647] | 0.595 [0.538, 0.643] | 0.188 [0.178, 0.198] |
| G | PyTorch fusion (all inputs) | 0.555 [0.492, 0.606] | 0.585 [0.534, 0.637] | 0.191 [0.180, 0.202] |

E is served. F (E + Whisper speech) was slightly better on validation (+0.008) but can't be computed the
same way for an upload (see limits). G is a small PyTorch network on all inputs: with about 3,000
training videos, gradient-boosted trees do better.

**Text model** (all 106,192 labelled videos, 15,929 test): Spearman **0.383 [0.369, 0.396]**, versus
0.180 [0.165, 0.195] for the best simple baseline (mean score by "has a title").

- **80% range:** covers **82.2% [79.4%, 84.7%]** of test videos (target 80%), using quantile models
  widened by split-conformal calibration on validation.
- **"Too close to call":** two edits whose predicted scores differ by less than **12 points**. Below
  that, validation pairs were ordered correctly less than 65% of the time.
- **Same pipeline in the app as in training (parity test):** on 10 validation videos, the app's own code
  reproduces the stored features and predictions (mean difference 0.005, at most 0.022 on the 0-1 scale).
- **Robustness:** 20 validation videos re-exported like a phone (1080 px, H.264 High, 48 kHz audio) keep
  their scores: Spearman 0.991 with the originals' predictions, mean difference 0.015.
- Details: [results/report_all.md](results/report_all.md), [results/final_table.md](results/final_table.md),
  [MODEL_CARD.md](MODEL_CARD.md).

Spearman is a rank correlation: 0 is random ordering, 1 is perfect. 0.6 means the model orders videos
clearly better than chance, but a single video's score is uncertain (hence the range).

## How it works

```mermaid
flowchart LR
  U[Upload .mp4/.mov<br/>5-90 s, <=100 MB] --> API[FastAPI<br/>checks file, saves job]
  API --> Q[(Redis queue)]
  Q --> W[Celery worker<br/>1 video at a time]
  W --> N[Normalise to the<br/>training format]
  N --> F[Features: hand-made video/audio,<br/>CLIP frames, title + description]
  F --> M[LightGBM: score + 80% range<br/>+ TreeSHAP reasons]
  M --> S[Similar training videos<br/>stats only]
  M --> T[Tips: local LLM via Ollama,<br/>or rule-based]
  W --> DB[(Postgres: job + result)]
  DB --> API --> WEB[Next.js website<br/>polls the job]
```

The upload is deleted after processing. The app never shows other people's frames, titles,
descriptions or links: similar videos appear as statistics only.

Training (offline): downloads -> Parquet + DuckDB/dbt warehouse -> features (text, PySceneDetect cuts,
motion, loudness, CLIP, Whisper) -> leakage checks (hash splits, near-duplicate scan) -> LightGBM
ablation -> one test run. Details: [PROGRESS.md](PROGRESS.md), [DECISIONS.md](DECISIONS.md),
[docs/learn/STUDY_GUIDE.md](docs/learn/STUDY_GUIDE.md).

## How to run

Needs Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 22 with pnpm, and ffmpeg.

**1. Website only, with a mock API (no models, no data, about 2 minutes):**

```bash
uv sync --no-default-groups --group dev        # serving packages + test tools (not the research stack)
uv run --no-sync uvicorn virallens.serving.mock_api:app --port 8000 &   # --no-sync: keep that small install
cd web && pnpm install && pnpm dev               # http://localhost:3000
```

**2. Full app locally** (needs the trained bundle in `models/serving/`, which is not in git: train it
with `uv run python -m virallens.models.final`, or copy it from a machine that has it):

```bash
cp .env.example .env                             # then edit it
redis-server &                                   # the job queue
uv run --no-sync uvicorn virallens.serving.api:app --port 8000 &
uv run --no-sync celery -A virallens.serving.worker worker --concurrency 1 &
cd web && pnpm dev
```

**3. Docker (everything: Postgres, Redis, API, worker, website):**

```bash
cp .env.example .env && docker compose up --build   # website :3000, API :8000/docs
```

**Tests:** `uv run --no-sync pytest -m "not slow"` (fast, runs in CI). The slow parity and robustness tests need
the data and models: `uv run pytest -m slow -s`.

## Honest limits

- **Research-only data.** SnapUGC is a research dataset of Snapchat Spotlight videos. The videos were
  downloaded from an unofficial Hugging Face mirror, because about two thirds of the original Snapchat
  links were dead, and the dead ones were biased toward high-scoring videos.
- **Survivorship bias.** Only videos that were posted and kept online are in the data.
- **Same creator in train and test.** Splits are random by video, not by creator. 84 of 680 test videos
  have a very similar training video (CLIP cosine at least 0.90). Without them, test Spearman is 0.581
  [0.522, 0.641] instead of 0.609: a small drop, but new creators may see slightly worse accuracy.
- **No silent videos in training.** Every training video had sound; silent uploads get a warning.
- **Speech is not used by the served model.** Whisper transcripts added only +0.008 validation Spearman,
  but they couldn't be reproduced for uploads (Whisper falls back to random sampling on about 38% of
  videos) and the Mac-only Whisper library doesn't run on a Linux server. See DECISIONS.md.
- **Test was looked at twice.** The test set was scored for the speech model F (0.595 [0.538, 0.643])
  before the parity test showed speech couldn't be served; the served model E was then scored (0.609
  [0.550, 0.659]). The switch was decided on validation numbers, not on test. The test numbers for the
  other rows were added after the choice, for this report only.
- **No per-platform scores.** Snapchat viewers aren't TikTok viewers; the score is "compared with
  Snapchat Spotlight videos".
- **Comparison with the 2025 SnapUGC challenge.** The challenge's leaderboard used its own hidden test
  set and both ECR and NAWP. This project has only `train_data.csv` (ECR, no NAWP; `val_data.csv` has no
  labels), so its test set is a held-out 15% of train, and its numbers aren't comparable with the
  leaderboard.

## Repository map

`src/virallens/` (data, features, models, serving) · `web/` (Next.js) · `tests/` · `results/` (all
metrics) · `docs/` (data card, learning notes, screenshots) · `dags/` (Airflow) · `warehouse/` (dbt) ·
`spark_jobs/` · `deploy/` (Caddy + production compose).
