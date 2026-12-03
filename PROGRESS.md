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

## In progress / next
- D4: CLIP + Whisper embeddings (`embeddings.py`) running on all 4,500 videos (about 5 h, resumable).
- Then: near-duplicate check, FAISS similar-video search, Phase E (ablation, fusion, final comparison).

## Key numbers
- train 106,192 / val_data 6,000 rows; no duplicate Ids; no Ids shared between files.
- ECR: uniform rank; every value = k / 127,775; 544 zeros (0.51%); 104,375 distinct values.
- Snapchat links: 67.5% dead in the 200-link test, 60% (decile 0) -> 90% (decile 9). Ok links mean ECR 0.422, dead 0.535.
- Subset vs full train: mean ECR 0.497 vs 0.498, KS distance 0.005 (chance level 0.020); title/description/hashtag/domain
  shares within 1 point.
- Video metadata: 4,500 readable, 99.8% vertical, 5.0-73.8 s (median 9.6), all have audio, median 1 MB.
- Splits (hash of Id, stratified): 74,332 / 15,930 / 15,930; video subset 3,136 / 683 / 681.
- Spark: 106,192 rows, 0 duplicates, 10 partitions, 21 jobs / 40 stages, 11-59 s.
- Baselines (test SROCC, 95% CI): always 0.5 n/a (MAE 0.252); mean by has_title 0.180 [0.165, 0.195];
  mean by hashtag bucket 0.170 [0.154, 0.184].
- LightGBM (text + simple features, 106k videos): best on val = tabular+TF-IDF+MiniLM, lr 0.02, val SROCC 0.388;
  **test SROCC 0.394 [0.381, 0.407]**, PLCC 0.410 [0.397, 0.423], MAE 0.221 [0.219, 0.223].
- 80% quantile range: test coverage 77.2% [76.6%, 77.9%], mean width 0.70.
- Handcrafted video/audio (train subset, Spearman with ECR): silence in first 3 s -0.18, seconds to first cut -0.16,
  loudness in first 3 s +0.15, cuts +0.15.

## Problems found (and what we did)
- About 2/3 of Snapchat links dead, biased against high ECR -> use the HF mirror.
- `.gitignore` pattern `data/` hid `src/virallens/data/` -> anchored to `/data/`.
- Split with `train_test_split(random_state=42)` put 4,466 of 4,500 subset videos in train (same random sequence as the
  subset sampling) -> split by hash of Id.
- Java 17 is installed by Homebrew but not on PATH -> Spark job sets JAVA_HOME itself.
- Spark couldn't resolve this Mac's hostname -> bind the driver to localhost.
- MLflow 3 refuses a plain folder store -> local SQLite file in mlruns/.
- LightGBM needed libomp -> `brew install libomp`.
- YouTube Trending archive answers automated requests with HTTP 403 -> Spark job uses our own data.
- Handcrafted extraction took 1.9 h, not the estimated 30-45 min (about 6 s per video per worker; not profiled) -> it saved progress, so no harm.
- transformers 5 changed CLIP's `get_image_features` to return an object -> use its `pooler_output`.
- CLIP frame grabbing ran at 0.3 videos/s (8 ffmpeg calls in a row per video) -> 4 threads, 0.6 videos/s.
