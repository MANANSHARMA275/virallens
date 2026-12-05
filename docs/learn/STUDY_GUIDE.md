# ViralLens study guide

Every tool in the order the project used it. For each one: what it is in one line, where it lives in
this repo, how it works here, the problems we actually hit, and two interview questions to practise.
The numbered notes in this folder (01-22) go deeper on each step.

---

## 1. uv (Python packages and environments)
- **One line:** a fast tool that installs Python packages and keeps them pinned in a lock file.
- **Files:** `pyproject.toml`, `uv.lock`.
- **Here:** `uv add <pkg>` adds a package; `uv sync --frozen` installs exactly the lock file (CI does
  this). Dependency groups keep the heavy research stack (Spark, MLflow, Whisper) out of the server.
- **Problems:** `mlx-whisper` installs only on macOS (platform marker), which later meant the Linux
  server had no Whisper at all.
- **Interview:** Why commit a lock file? What does a platform marker do, and what can go wrong with it?

## 2. requests + Hugging Face Hub (downloading the videos)
- **One line:** fetch 4,500 videos, with retries, logging every failure instead of crashing.
- **Files:** `src/virallens/data/download.py`, note 01.
- **Here:** 450 videos per ECR decile; the original Snapchat links were tested first.
- **Problems:** 67.5% of Snapchat links were dead, and more often for high-ECR videos (60% -> 90%), so
  using them would have biased the data. Switched to a Hugging Face mirror.
- **Interview:** How can missing data bias a model? How did you check whether your subset matched the full set?

## 3. pandas + Parquet (ingest)
- **One line:** read the CSV once (Id as a string), clean it, save typed columnar files.
- **Files:** `src/virallens/data/ingest.py`, `data/parquet/`, note 04.
- **Here:** hashtags are counted *before* whitespace is stripped (the dataset replaced `#` with a
  space); checksums prove re-runs give identical data.
- **Problems:** the parity test failed when it fed already-cleaned text back in (one hashtag lost):
  the app must get raw text, like training did.
- **Interview:** Why Parquet instead of CSV? Why must Id be read as a string?

## 4. ffprobe / ffmpeg (video metadata and normalising)
- **One line:** read a video's codec, size, fps and rotation; re-encode when needed.
- **Files:** `src/virallens/data/video_meta.py`, `src/virallens/serving/normalize.py`, note 03.
- **Here:** uploads are converted to the training format (480 px wide, at most 60 fps, H.264 + AAC);
  files already in that format are left untouched, so parity can be exact.
- **Problems:** phones store portrait video as landscape plus a rotation flag; 49 training videos are
  above 31 fps, so the fps cap had to be 60, not 30.
- **Interview:** What is train/serve skew? Why not re-encode every upload?

## 5. Jupyter (EDA)
- **One line:** first look at the data, with outputs limited to counts and charts.
- **Files:** `notebooks/02_eda.ipynb`, note 05.
- **Here:** ECR is uniform (a rank), 35% of videos have no text, and link domain correlates with ECR.
- **Problems:** the outputs must never show raw titles, descriptions or links (privacy rule).
- **Interview:** What did the ECR distribution tell you about the target? What is a leakage-prone feature you found?

## 6. DuckDB + dbt (warehouse) and SQL
- **One line:** SQL models with tests and documentation, run on a local analytical database.
- **Files:** `warehouse/`, `sql/`, notes 06-07.
- **Here:** 6 models including a Spark mart; 30/30 data tests pass; 30 practice questions.
- **Interview:** What does a dbt test check? What is the difference between a view and a table model?

## 7. Streamlit (dashboard)
- **One line:** a quick internal dashboard in pure Python.
- **Files:** `ui/dashboard.py`, note 08.
- **Interview:** When is Streamlit the right tool, and when is it not?

## 8. Spark (PySpark)
- **One line:** distributed data processing; here run locally on the full 106k rows.
- **Files:** `spark_jobs/snapugc_stats.py`, note 09.
- **Problems:** Java 17 was installed but not on PATH, so the job sets JAVA_HOME itself.
- **Interview:** What are a job, a stage and a partition? Why is Spark overkill for 106k rows?

## 9. Airflow
- **One line:** schedules a pipeline as a graph of tasks (a DAG).
- **Files:** `dags/virallens_pipeline.py`, note 10.
- **Here:** 5 tasks pass `airflow dags test` in 260 s.
- **Interview:** What makes a task idempotent? What happens when a task fails halfway?

## 10. scikit-learn: splits, metrics, bootstrap
- **One line:** reproducible splits, Spearman/PLCC/MAE, and 95% confidence intervals by resampling.
- **Files:** `src/virallens/models/splits.py`, `evaluate.py`, note 11.
- **Here:** splits use a hash of Id (stratified by decile), so a video's split never depends on row order.
- **Problems:** `train_test_split(random_state=42)` put 4,466 of 4,500 subset videos in train, because
  the subset was sampled with the same random sequence. Hash splits fixed it.
- **Interview:** Why Spearman for this target? What does a bootstrap confidence interval mean?

## 11. TF-IDF + MiniLM + LightGBM (text model)
- **One line:** word counts plus sentence meaning, fed to gradient-boosted trees.
- **Files:** `src/virallens/features/text.py`, `src/virallens/models/text_model.py`, note 12.
- **Here:** test Spearman 0.383 [0.369, 0.396], about double the best baseline (0.180).
  Out-of-fold scores (5 folds) feed the video model, so it doesn't over-trust a score made from its own label.
- **Problems:** `is_bolt_domain` (which server hosted the file) was a top-5 feature, but an upload has no
  link. Removed, at a cost of 0.014 Spearman.
- **Interview:** What is out-of-fold stacking and why is it needed? Why fit TF-IDF on train only?

## 12. MLflow
- **One line:** logs every run's settings and metrics.
- **Files:** `mlruns/`, `results/experiments.md`.
- **Interview:** What would you log for a run so it can be reproduced?

## 13. SHAP + quantile models + conformal (reasons and ranges)
- **One line:** TreeSHAP splits a prediction into per-feature pushes; quantile models give a range.
- **Files:** `src/virallens/models/final.py`, `serving/pipeline.py`, note 13.
- **Here:** SHAP values are grouped (all CLIP parts = "visual content"). The raw 80% range covered 75%;
  split-conformal widening (+0.034, measured on val) brings test coverage to 82.2%.
- **Interview:** What does a SHAP value add up to? How does conformal calibration work?

## 14. OpenCV, PySceneDetect, librosa (hand-made video/audio features)
- **One line:** cuts, motion, brightness, loudness and silence, especially in the first 3 seconds.
- **Files:** `src/virallens/features/video.py`, `audio.py`, `handcrafted.py`, note 14.
- **Problems:** the run took 1.9 h on 8 GB RAM; frame grabs were parallelised.
- **Interview:** Which hook features mattered most? Why are cut counts sensitive to resolution?

## 15. CLIP and Whisper (PyTorch, Transformers, MLX)
- **One line:** CLIP turns frames into "what it looks like" vectors; Whisper turns speech into text.
- **Files:** `src/virallens/features/embeddings.py`, `features/pca.py`, note 15.
- **Here:** 8 frames per video, PCA down to 32 numbers fitted on train only. CLIP adds the most
  (0.487 -> 0.590 validation Spearman).
- **Problems:** the D4 slowdown; the "3,652 Whisper" confusion (a resumed run counts only what's left);
  Whisper's random fallback made transcripts impossible to reproduce, so speech is not served.
  GPU batch size changes CLIP's last digits (cosine 0.999+), so parity allows a small tolerance
  (mean 0.005). Robustness: phone re-exports keep Spearman 0.991.
- **Interview:** Why reduce embeddings with PCA before LightGBM? How would you make Whisper deterministic?

## 16. FAISS (near-duplicates)
- **One line:** fast vector search; here a range search for CLIP cosine above 0.97.
- **Files:** `src/virallens/models/dedup.py`, note 16.
- **Here:** 7 pairs, 1 crossing splits (val-test), dropped from evaluation via `load_splits()`.
- **Problems:** on macOS, FAISS and LightGBM each bring their own OpenMP library; together they crash
  (exit 139). The same clash made PyTorch hang next to LightGBM. Rule: never both in one process. The
  app uses plain NumPy search; FAISS tests run in a child process.
- **Interview:** Why check for near-duplicates across splits? How did you debug a crash with no Python error?

## 17. PyTorch (fusion model)
- **One line:** a small neural network with one block per input type.
- **Files:** `src/virallens/models/fusion.py`.
- **Here:** 0.555 validation Spearman vs 0.590 for LightGBM: with 3,136 videos, trees win.
- **Interview:** Why can trees beat a neural net on small tabular data? What does early stopping protect against?

## 18. FastAPI + Pydantic, Celery + Redis, SQLAlchemy + Postgres (serving)
- **One line:** the API accepts uploads, a queue hands them to a worker, results go to a database.
- **Files:** `src/virallens/serving/` (api, worker, db, schemas, uploads), notes 18-19.
- **Here:** checks for mp4/mov, at most 100 MB and 5-90 s; worker concurrency 1; uploads deleted after use.
- **Interview:** Why a queue instead of doing the work in the request? What does `acks_late` change?

## 19. Ollama (tips)
- **One line:** a local LLM writes 3 tips; a rule-based fallback is used if it's unreachable or invents numbers.
- **Files:** `src/virallens/serving/explain.py`, note 20.
- **Interview:** How do you stop an LLM from inventing numbers? Why have a non-LLM fallback?

## 20. Next.js, React, Tailwind, three.js (website)
- **One line:** the public site: scroll story, upload, results, compare.
- **Files:** `web/`, note 21.
- **Problems:** pinned sections gave empty element screenshots; chart text was 5 px; a production build
  now refuses placeholder numbers.
- **Interview:** What is a static build? How do you keep fake numbers from reaching production?

## 21. Docker, docker compose, GitHub Actions, Caddy (shipping)
- **One line:** containers for every part, CI on every push, HTTPS reverse proxy for the server.
- **Files:** `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `deploy/`, note 22.
- **Problems:** the repo had grown to 112 MB from screenshots and unreachable data blobs; history was
  rewritten and the rest kept out of git.
- **Interview:** Why mount models instead of baking them into the image? What does CI run, and what does it skip?

## 22. Problems 22-30 from the last days (full list: PROGRESS.md)
- **22. Whisper not reproducible.** On ~38% of videos Whisper falls back to random sampling, and mlx-whisper
  is Mac-only. Speech was dropped from the served model. *Learning:* check that every input can be recomputed
  identically, on the server's OS, before trusting its gain.
  *Interview:* How would you make Whisper deterministic? Why did a +0.008 gain not justify keeping it?
- **23. The PyTorch / FAISS / LightGBM process split.** Two OpenMP copies in one process: a crash (FAISS) or a
  hang (PyTorch). They now never share a process. *Learning:* exit 139 = native crash; 0% CPU forever = waiting.
  *Interview:* How did you find the cause of a crash with no Python traceback? What does `sample <pid>` show?
- **24. The ffmpeg export hang.** ffmpeg 9.1's built-in AAC encoder looped forever at 48 kHz/192k on some files;
  found by removing one option at a time. *Learning:* bisect a failing command; make test inputs first.
  *Interview:* How did you narrow down which part of a long command was failing?
- **25. The workflow-permission push.** GitHub refused changes to `.github/workflows/` without the `workflow`
  token scope. *Learning:* check `gh auth status` and token scopes before pushing CI changes.
  *Interview:* Why does GitHub treat workflow files specially?
- **26. The LLM tip leaked a field name** ("... (effect_points: 27.9)"). Tips with field names or JSON brackets
  now fall back to the rule-based tips. *Learning:* an LLM copies what it sees; check the output's form too.
  *Interview:* What three checks guard the LLM tips, and what can still get through?
- **27. Docker on this Mac.** No Docker Desktop, no compose plugin, a leftover credential helper: colima and a
  project-only Docker config; now OrbStack. *Learning:* keep tool settings per project, so nothing global breaks.
  *Interview:* What is a Docker "context", and what does DOCKER_HOST change?
- **28. CI red, Mac green.** CI installs only the serving packages; a test imported training code (MLflow).
  *Learning:* run CI's exact install in a fresh clone before pushing. *Interview:* Why can a full local
  environment hide a missing-dependency bug?
- **29. Hidden system libraries.** Removing Debian's ffmpeg also removed libgomp (LightGBM) and libGL/libxcb
  (OpenCV), which it had installed as side effects. Now explicit, plus an import check during the build.
  *Learning:* `ldd` shows a compiled file's libraries; fail the build, not the first user.
  *Interview:* Why did the image work before, and how did you find every missing library at once?
- **30. The LLM "rephrased" by deleting the numbers.** Asked only to rephrase, llama3.2:3b dropped every number
  and once flipped a tip's meaning. Rephrasings must now keep the rule-based tips' numbers; rules are the
  server default. *Learning:* test a guard on what the model really does. *Interview:* Why are rule-based tips
  the default, and what check would still miss a meaning flip?

---

## Study order, 6-17 December

| Day | Topic | Read | Practise |
| --- | --- | --- | --- |
| 6 Dec | The problem, data and its biases | README, DATA_CARD, notes 01-02 | Explain survivorship bias and the dead links in 2 minutes |
| 7 Dec | Pandas, Parquet, ffprobe, EDA | notes 03-05 | Re-run the ingest; explain why Id is a string |
| 8 Dec | SQL, dbt, DuckDB | notes 06-07 | Do 10 of the SQL practice questions without looking |
| 9 Dec | Spark and Airflow | notes 09-10 | Draw the DAG; explain partitions |
| 10 Dec | Splits, metrics, bootstrap | note 11 | Compute a bootstrap CI by hand in a notebook |
| 11 Dec | Text model, stacking, leakage | note 12, DECISIONS (skew audit) | Explain OOF scores and the link-domain removal |
| 12 Dec | SHAP, ranges, conformal | note 13 | Explain one result's top 5 reasons |
| 13 Dec | Video/audio features, CLIP, Whisper, PCA | notes 14-15 | Explain why speech isn't served |
| 14 Dec | Near-duplicates, FAISS, OpenMP crash | note 16, PROGRESS problems list | Tell the crash-debugging story |
| 15 Dec | Serving: API, queue, worker, DB, LLM tips | notes 18-20 | Trace one upload end to end |
| 16 Dec | Website, Docker, CI, deploy | notes 21-22, deploy/ | Run the mock mode from a fresh clone |
| 17 Dec | Mock interview | INTERVIEW_PREP (when written), this guide's questions | Answer 20 questions out loud |
