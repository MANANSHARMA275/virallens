# ViralLens

**Upload a short vertical video and see how well its first seconds hold viewers, compared with
thousands of real Snapchat Spotlight videos, with the reasons and an honest range.**

ViralLens predicts a video's *hook score*: the share of viewers who keep watching past the first
seconds (ECR in the SnapUGC dataset). It shows the score as "better than about X% of short videos in
our dataset", an 80% range, the top 5 reasons in plain words, statistics of similar training videos,
and three tips. You can also compare two edits of the same video.

> A research demo, not a guarantee. It was trained on Snapchat Spotlight videos only; it gives no
> per-platform score (TikTok, Reels, Shorts).

| Analyze (desktop) | Compare (desktop) | Analyze (phone) |
| --- | --- | --- |
| ![Analyze result](docs/screenshots/desktop-analyze-result.png) | ![Compare result](docs/screenshots/desktop-compare-result.png) | ![Phone result](docs/screenshots/mobile-analyze-result.png) |
| ![Hero](docs/screenshots/desktop-hero.png) | ![Data section](docs/screenshots/desktop-data.png) | ![Phone hero](docs/screenshots/mobile-hero.png) |

*Screenshots are from website milestone (a), before the final model: the numbers in them are
placeholders. The live site shows the real numbers below.*

## Results

All numbers are on held-out **test** videos the model never saw while being built, with 95% bootstrap
confidence intervals (1,000 resamples). Choices were made on the validation set.

**Video model** (4,500 downloaded videos: 3,136 train / 683 val / 680 test):

| Model | Test Spearman [95% CI] | Test MAE [95% CI] |
| --- | --- | --- |
| **ViralLens (LightGBM: video + audio, text score, CLIP visual content)** | **0.609 [0.550, 0.659]** | 0.184 [0.175, 0.195] |
| Text only (title + description) | 0.428 [0.361, 0.488] | 0.222 [0.211, 0.232] |
| Hand-made video + audio features only | 0.378 [0.312, 0.439] | 0.225 [0.214, 0.236] |
| Always predict 0.5 | n/a | 0.254 |

**Text model** (all 106,192 labelled videos, 15,929 test): Spearman **0.383 [0.369, 0.396]**, versus
0.180 [0.165, 0.195] for the best simple baseline (mean score by "has a title").

- **80% range:** covers **82.2% [79.4%, 84.7%]** of test videos (target 80%), using quantile models
  widened by split-conformal calibration on validation.
- **"Too close to call":** two edits whose predicted scores differ by less than **12 points**. Below
  that, validation pairs were ordered correctly less than 65% of the time.
- **What each input adds** (validation Spearman, same 683 videos): hand-made 0.381 -> + text score 0.487
  -> + CLIP 0.590 -> + Whisper speech 0.598 (not served, see limits) | PyTorch fusion of everything 0.555.
  Full table: [results/final_table.md](results/final_table.md).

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
uv sync --no-default-groups --group dev        # serving packages + test tools
uv run uvicorn virallens.serving.mock_api:app --port 8000 &
cd web && pnpm install && pnpm dev               # http://localhost:3000
```

**2. Full app locally** (needs the trained bundle in `models/serving/`, which is not in git: train it
with `uv run python -m virallens.models.final`, or copy it from a machine that has it):

```bash
cp .env.example .env                             # then edit it
redis-server &                                   # the job queue
uv run uvicorn virallens.serving.api:app --port 8000 &
uv run celery -A virallens.serving.worker worker --concurrency 1 &
cd web && pnpm dev
```

**3. Docker (everything: Postgres, Redis, API, worker, website):**

```bash
cp .env.example .env && docker compose up --build   # website :3000, API :8000/docs
```

**Tests:** `uv run pytest -m "not slow"` (fast, runs in CI). The slow parity and robustness tests need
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
- **Test was looked at twice.** The test set was scored for the speech model (0.595 [0.538, 0.643])
  before the parity test showed speech couldn't be served; the served model was then scored once
  (0.609). The switch was decided on validation numbers, not on test.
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
