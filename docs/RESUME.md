# Resume bullets: ViralLens

- Built **ViralLens**, an end-to-end ML product that predicts a short video's hook (viewer retention in the
  first seconds) from 106k labelled Snapchat Spotlight videos; LightGBM on hand-made video/audio features,
  a stacked text model and CLIP embeddings reaches **0.61 Spearman [0.55, 0.66] on 680 held-out test
  videos**, vs 0.43 for text alone, with calibrated 80% ranges (82% test coverage) and SHAP reasons.
- Shipped it as a full-stack app: **FastAPI + Celery + Redis + Postgres** worker pipeline, a **Next.js**
  site, Docker Compose, GitHub Actions CI and per-IP rate limiting; analyses take ~15-25 s on a laptop CPU,
  with uploads deleted after processing and no other users' content ever shown.
- Found and fixed **train/serve skew** with parity and robustness tests: removed a hosting feature worth
  0.014 Spearman, normalised uploads to the training format (phone re-exports keep 0.99 rank agreement),
  and dropped Whisper speech features whose transcripts couldn't be reproduced.
- Built the data platform around it: downloads with bias checks (two thirds of source links were dead,
  biased toward strong videos), Parquet + DuckDB/dbt warehouse with 30 tests, a Spark job, an Airflow DAG
  and leakage checks (hash splits, FAISS near-duplicate scan).
