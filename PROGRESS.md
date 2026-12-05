# Progress

## Done
- Day 0-1: project setup; first-look notebook (Id and ECR only in outputs).
- Task 1: downloader (`src/virallens/data/download.py`, `--source hf|snap`). 4,500 / 4,500 videos, 450 per decile,
  0 failures, 6.47 GB (4,431 from the Hugging Face mirror, 69 from Snapchat links during testing).
- Task 2 (A3): bias check (`bias_check.py`) and `docs/DATA_CARD.md`.
- Task 3 (A2): ffprobe metadata (`video_meta.py`) -> data/parquet/video_meta.parquet.
- Task 4: ingest to Parquet (`ingest.py`), idempotent (same checksums on re-run).
- Task 5 (A4): `notebooks/02_eda.ipynb` with 5 findings.
- Task 6 (A5): dbt + DuckDB warehouse (`warehouse/`), 6 models incl. the Spark mart, 30/30 tests pass, docs generated.
- Task 7: 30 SQL practice questions + solutions, all run (`sql/`).
- Task 8: Streamlit dashboard (`ui/dashboard.py`), 4 charts with computed findings; starts without errors.
- B1: Spark job `spark_jobs/snapugc_stats.py` (on our own data; the YouTube archive refused automated access).
- C1-C5: splits, evaluation with bootstrap CIs, MLflow + results/experiments.md, baselines, text features,
  LightGBM (13 runs).
- B2: Airflow DAG (`dags/virallens_pipeline.py`) passes `airflow dags test` (5 tasks, 260.6 s).
- C6-C7: SHAP summary, quantile prediction ranges, `results/main_table.md`.
- D1-D3: video and audio features (`video.py`, `audio.py`, `handcrafted.py`): 4,500 videos, 21 features, 0 errors, 1.9 h.

- D4: CLIP + Whisper embeddings (`embeddings.py`): 4,500 / 4,500 videos, 0 Whisper errors; 80.2% have speech.
- Website milestone (a): builds without Phase E on placeholder numbers (every number tagged "placeholder"),
  runs against a mock API (`serving/mock_api.py`); screenshots at 1440 / 390 px; a Vercel production build
  refuses placeholder numbers.
- Near-duplicate check (`models/dedup.py`): 7 pairs, 1 cross-split (val-test); 1 test video left out of
  evaluation everywhere via `load_splits()`.
- T3 skew audit (DECISIONS.md): removed `is_bolt_domain` (hosting) and `fps` (encoding); uploads normalised to
  the training format (`serving/normalize.py`); text model retrained (`models/text_model.py`) + 5-fold
  out-of-fold text scores for every train row.
- T4 look-alike index for the app: 3,136 train-split videos only, stats only (no Ids, titles, frames).
- T5 Phase E (`models/final.py`, results/experiments.md, results/final_table.md): ablation A-G on the same
  683 val videos; chosen F (LightGBM, all inputs); test scored once; bundle in models/serving; website
  numbers real (`"placeholder": false`).
- Served model changed F -> **E** after the parity test (Whisper can't be reproduced; see DECISIONS).
- R1 (evening): leftover ffmpeg from the robustness diagnosis killed (100% CPU for 24 min; it ignored SIGTERM,
  so `timeout` couldn't stop it). Swap 6.8 GB -> 7.0 GB used (macOS frees swap lazily).
- R2: serving matches model E: no Whisper in the upload pipeline (worker loads bundle + CLIP + MiniLM only);
  the app refuses a bundle that needs speech; reasons and tips can't mention speech (test); website Results
  explains why Whisper was tried and dropped.
- R3 robustness (20 val videos re-exported like a phone: 1080 px, H.264 High 8 Mbit/s, 48 kHz AAC): all 20
  exports made; Spearman vs original 0.991, mean |diff| 0.015, max 0.036 -> PASS (needs >= 0.9 and <= 0.05).
  Features that moved most: cuts in the first 3 s (0.15 SD), cuts per minute (0.09 SD), tempo (0.04 SD).
  The earlier "hang" was ffmpeg 9.1's built-in AAC encoder looping forever at 48 kHz/192k on some files;
  exports now use the Mac's AudioToolbox/VideoToolbox encoders, capped with -t, 60 s timeout each.
- R4 milestone b, real stack (FastAPI + Celery worker + Redis + Postgres + Next.js, tips from Ollama llama3.2:3b),
  driven from the website: strong hook -> 79 (real percentile 95), weak -> 9 (real 7), no speech -> 45 (real 43).
  Upload-to-done: 69 s for the first job (Ollama cold start), then 21-23 s; 8 s with everything warm.
  Compare (original vs first 2 s cut): 79 vs 75 -> "too close to call" (threshold 12 points), 18 s.
  28 screenshots (1440 + 390 px) -> ~/Desktop/milestone-b.zip. Problem found: the LLM tip leaked a field name
  ("effect_points: 27.9") -> fixed in R5.
- R5 hardening: per-IP rate limit (RATE_LIMIT_PER_HOUR, default 10; a compare counts 2; 429 + Retry-After;
  uvicorn --proxy-headers so it sees visitors, not Caddy); uploads deleted after every job (success or failure,
  both compare files) plus a cleanup of files older than UPLOAD_MAX_AGE_SECONDS (1 h) on each upload and at
  worker start; CORS allow-list from WEB_ORIGINS; worker concurrency 1; the API never imports the models
  (test); /health. LLM tips with field names or JSON brackets now fall back to the rule-based tips (test).
  60 fast tests pass. Tips from llama3.2:3b are correct but generic (a small local model).
- T6 parity test (10 val videos): handcrafted, text, CLIP (cosine >= 0.999) and text score match; predictions
  mean difference 0.0047, max 0.022. README and docs/learn/STUDY_GUIDE.md written.

## In progress / next
- Not done today (ran out of time after the STOP and the Whisper investigation): the real-stack run (API +
  Celery + Redis + Postgres + web) with 3 analyses + 1 compare, milestone-b screenshots and zip, Docker build
  and `docker stats`, T7 hardening (rate limit, upload cleanup job, CORS from env check), deploy/README.md,
  MODEL_CARD.md, DATA_CARD update, RESUME, INTERVIEW_PREP, DEMO_SCRIPT update, fresh-clone check, Lighthouse.

## Key numbers
- train 106,192 / val_data 6,000 rows; no duplicate Ids; no Ids shared between files.
- ECR: uniform rank; every value = k / 127,775; 544 zeros (0.51%); 104,375 distinct values.
- Snapchat links: 67.5% dead in the 200-link test, 60% (decile 0) -> 90% (decile 9). Ok links mean ECR 0.422, dead 0.535.
- Subset vs full train: mean ECR 0.497 vs 0.498, KS distance 0.005 (chance level 0.020); title/description/hashtag/domain
  shares within 1 point.
- Video metadata: 4,500 readable, 99.8% vertical, 5.0-73.8 s (median 9.6), all have audio, median 1 MB.
- Splits (hash of Id, stratified): 74,332 / 15,930 / 15,930; video subset 3,136 / 683 / 681.
  After the near-duplicate drop: 74,332 / 15,930 / 15,929; video subset 3,136 / 683 / 680.
- Near-duplicates (CLIP > 0.97): 7 pairs = 6 train-train, 0 train-val, 0 train-test, 1 val-test (limit ~7 per split).
- Whisper: all 4,500 videos have an audio track and a Whisper run; 891 (19.8%) have no confident speech
  (empty transcript -> all-zero speech vector, has_speech = 0). Within each ECR decile, mean ECR with and
  without speech differs by at most 0.009; overall 0.509 vs 0.449 because no-speech videos are more common
  in low deciles (98 in decile 1 vs 47 in decile 10).
- Spark: 106,192 rows, 0 duplicates, 10 partitions, 21 jobs / 40 stages, 11-59 s.
- Baselines (test SROCC, 95% CI): always 0.5 n/a (MAE 0.252); mean by has_title 0.180 [0.165, 0.195];
  mean by hashtag bucket 0.170 [0.154, 0.184].
- Text-only LightGBM (106k videos, tabular+TF-IDF+MiniLM, lr 0.02, 2,142 trees), after removing the link domain:

  | | Val SROCC | Val PLCC | Val MAE | Test SROCC [95% CI] |
  | --- | --- | --- | --- | --- |
  | Old (with `is_bolt_domain`, superseded) | 0.388 | 0.404 | 0.223 | 0.394 [0.381, 0.407] |
  | **New (no hosting features)** | **0.374** | **0.393** | **0.225** | **0.383 [0.369, 0.396]** |

  New test PLCC 0.401 [0.387, 0.413], MAE 0.223 [0.221, 0.225]. The link domain was worth about 0.014 SROCC:
  real signal in the dataset, but an upload has no link, so the app could never use it.
  Out-of-fold train SROCC 0.374 (equal to val, so the OOF scores are not over-optimistic).
- 80% quantile range (text model): test coverage 77.2% [76.6%, 77.9%], mean width 0.70.
- Phase E, video subset (3,136 / 683 / 680), val Spearman: B text only 0.389, C hand-made 0.381, D + text score
  0.487, E + CLIP 0.590, **F + Whisper 0.598 (chosen)**, G PyTorch fusion 0.555 (best of 3 settings).
- **Served model E, test: Spearman 0.609 [0.550, 0.659]**, MAE 0.184 [0.175, 0.195]; 80% range coverage 82.2%
  [79.4%, 84.7%]; too close to call below 12 points; far-from-train test videos 0.581 [0.522, 0.641].
- First test look (F, before the switch): Spearman 0.595 [0.538, 0.643], PLCC 0.597 [0.542, 0.644], MAE 0.188 [0.178, 0.198];
  text only 0.428 [0.361, 0.488]; hand-made only 0.378 [0.312, 0.439]; always 0.5 MAE 0.254.
  Val -> test drop 0.003 (alarm at 0.08); below the 0.75 alarm.
- 80% range (quantile models + conformal widening +0.033 on val): test coverage 76.2% -> **82.5% [79.8%, 85.1%]**,
  mean width 0.68.
- "Too close to call": predicted difference below **11 points** (val pairs; above it, every 1-point bin orders
  pairs correctly at least 65% of the time).
- Same-creator check: 596 of 680 test videos have no train video with CLIP cosine >= 0.90; on them Spearman 0.569
  [0.510, 0.628] vs 0.595 on all (drop 0.027, below the 0.03 note threshold; still listed as a limit).
- Handcrafted video/audio (train subset, Spearman with ECR): silence in first 3 s -0.18, seconds to first cut -0.16,
  loudness in first 3 s +0.15, cuts +0.15.

## Problems found (and what we did)
- About 2/3 of Snapchat links dead, biased against high ECR -> use the HF mirror.
- `.gitignore` pattern `data/` hid `src/virallens/data/` -> anchored to `/data/`.
- Split with `train_test_split(random_state=42)` put 4,466 of 4,500 subset videos in train (same random sequence as the
  subset sampling) -> split by hash of Id.
- Java 17 is installed by Homebrew but not on PATH -> Spark job sets JAVA_HOME itself.
- Link-domain skew: `is_bolt_domain` was a top-5 SHAP feature, but it describes where the dataset hosted the file,
  and an upload has no link -> removed, text model retrained (val SROCC 0.388 -> 0.374).
  *Learning:* before training, ask of every feature "can the app compute this from an upload, the same way?"
- LightGBM + FAISS crash (exit 139, no Python error): on macOS, `faiss` ships its own copy of OpenMP
  (`libomp.dylib`); LightGBM loads a different one; with both in one process, LightGBM training segfaults.
  `faulthandler` showed the crash inside LightGBM. Fix: never import both in one process; the app's look-alike
  search uses plain NumPy (3,136 vectors: exact and fast); FAISS only in the near-duplicate scan.
  *Learning:* a silent exit 139 is a native crash; `python -X faulthandler` shows where.
- PyTorch + LightGBM hang: Phase E stopped at row G with 0% CPU. `sample <pid>` showed PyTorch waiting in an
  OpenMP barrier while a second libomp (LightGBM's) was loaded. Same root cause as the FAISS crash, different
  symptom. Fix: the PyTorch model runs in its own child process (`models/fusion.py`), fed through Parquet files;
  a test checks that module never loads LightGBM.
  *Learning:* a process at 0% CPU that never finishes is waiting, not working; a stack sample shows on what.
- The FAISS crash came back in pytest (the STOP, 5 Dec): conftest imported FAISS first, which protected small
  LightGBM work but not loading the real model. Fix: FAISS tests run in a child process; a test checks the app
  and training never load FAISS. *Learning:* a workaround that "seems fine" isn't a fix; follow the rule fully.
- Parity test fed cleaned text: hashtags are counted before stripping, so cleaned text lost one. The test now
  reads the raw CSV text (read-only), like a user's input. *Learning:* parity tests must start from raw input.
- Whisper not reproducible: on ~38% of videos Whisper fell back to random sampling (temperature 1.0), so stored
  transcripts differ from a re-run; and mlx-whisper is macOS-only. Speech dropped from the served model (+0.008
  only). *Learning:* check that every model input can be recomputed identically before trusting its gain.
- Schedule: the STOP pause and the Whisper investigation used most of the afternoon; T6-T10 were cut (above).
- Spark couldn't resolve this Mac's hostname -> bind the driver to localhost.
- MLflow 3 refuses a plain folder store -> local SQLite file in mlruns/.
- LightGBM needed libomp -> `brew install libomp`.
- YouTube Trending archive answers automated requests with HTTP 403 -> Spark job uses our own data.
- Handcrafted extraction took 1.9 h, not the estimated 30-45 min (about 6 s per video per worker; not profiled) -> it saved progress, so no harm.
- transformers 5 changed CLIP's `get_image_features` to return an object -> use its `pooler_output`.
- CLIP frame grabbing ran at 0.3 videos/s (8 ffmpeg calls in a row per video) -> 4 threads, 0.6 videos/s.
- Near-duplicates just below the threshold (CLIP 0.95-0.97) are different videos by the same creator, not reposts.
  The dataset has no creator Id, so a creator can appear in train and test -> listed as a limitation.
