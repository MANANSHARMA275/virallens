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
- R6 Docker (colima, 4 GB VM): images build from uv.lock (`--frozen`); backend 5.81 GB (Python env 2.0 GB,
  torch 688 MB CPU-only), web 291 MB. Full stack up, all 5 containers healthy. First run in Docker found a
  real bug: the upload pipeline imported training code (MLflow isn't in the server image) -> every analysis
  failed; `features_matrix` moved to `features/text.py` + a test that blocks MLflow. After the fix, Docker
  scores equal the Mac's: strong 79, weak 9, no speech 45; compare 79 vs 75 "too close to call".
  11-20 s per analysis once warm (69 s for the first: Ollama cold start). Ollama on the host IS reachable
  from colima; its first answer invented numbers -> rule-based tips used (the safety net worked).
  docker stats: worker 1.32-1.40 GB, api 158 MB, web 46 MB, postgres 32 MB, redis 6 MB (about 1.65 GB).
- R6 parity INSIDE Docker (Linux): text, CLIP (cosine >= 0.999) and text score pass; hand-made features and
  predictions FAIL: brightness_first3s off by 0.008, predictions mean 0.0073 (limit 0.005), max 0.023.
  Cause: Debian's ffmpeg 7.1 vs the Mac's ffmpeg 9.1 (which made the training features); ffmpeg's scaler
  changed after 7.x; every Python library is the same version. Planned fix (not applied): install ffmpeg 9.1
  in the image from BtbN's static builds; the download of that prebuilt binary was refused by the
  permission check, so it waits for Manan's decision (see the final report).
- R7 docs: README (val + test for every row on the same videos, parity, robustness, limits, 2025 challenge),
  MODEL_CARD.md, DATA_CARD update, deploy/README.md, docs/RESUME.md, docs/INTERVIEW_PREP.md (40 Q&As),
  docs/DEMO_SCRIPT.md (2 min), problems 1-27 above, STUDY_GUIDE problems 22-25.
- R8 fresh clone (local clone into /tmp, README mock steps): works (website 200, mock analysis done), after one
  README fix: plain `uv run` re-installed the research stack (88 packages) -> README uses `uv run --no-sync`.
  Push: not done (Manan is fixing the GitHub login); all commits are local.
- Lighthouse (mobile, production build on :3000): performance 70, accessibility 96, best practices 100, SEO 100;
  LCP 0.8 s, CLS 0, but Total Blocking Time 5.7 s (three.js hero + scroll animations on the main thread).
  -> done in P4 below.
- T6 parity test (10 val videos): handcrafted, text, CLIP (cosine >= 0.999) and text score match; predictions
  mean difference 0.0047, max 0.022. README and docs/learn/STUDY_GUIDE.md written.
- P1 (6 Dec) ffmpeg 9.1 in the image: static BtbN build `n9.1-10-g918444b930` (release autobuild-2026-12-05-12-43),
  arm64 + amd64, sha256 checked in the Dockerfile, no fallback. Parity INSIDE Docker now passes like on the Mac:
  hand-made features within 1e-4, predictions mean 0.0047, max 0.022 (was 0.0073 with Debian's 7.1). Found on the
  way: removing Debian's ffmpeg also removed libgomp1 (LightGBM) and libxcb1/libgl1/libglib2.0 (OpenCV) -> added
  explicitly + an import check that fails the build (problem 29). Engine: OrbStack (see P2).
- P2 (6 Dec) Docker housekeeping. The stack had run on **colima** (installed 21 Jul, before this project; only
  started by Claude). OrbStack (installed 1 Dec) is now the engine: logs/docker_env.sh points at it. Docker
  Desktop: not installed (its app is gone; only a 5.7 MB settings folder is left). Disk: colima's VM disk 26 GB
  (folder 28 GB, stopped), OrbStack 3.7 GB image + 5.5 GB build cache, Mac free 20 GB. Nothing deleted.
  Backend image: no CUDA/nvidia packages (uv.lock already resolves torch 2.15.0+cpu on Linux); the biggest
  waste was uv's download cache inside the image (1.7 GB) -> BuildKit cache mount (in the P1 commit, to avoid a
  third hour-long download): 5.61 -> **3.67 GB**. Layers: Python env 2.1 GB (torch 683 MB, llvmlite 169 MB,
  pyarrow 155 MB, transformers 122 MB), ffmpeg 272 MB, system libraries 219 MB, Debian 109 MB. Parity unchanged.
- P3 (6 Dec) proxy headers: the API trusts X-Forwarded-For ONLY from Caddy's fixed address (172.28.0.10 on a
  fixed 172.28.0.0/24 network; was "*"); locally `--no-proxy-headers`. Tested on the prod compose with Caddy on
  plain HTTP: a forged `X-Forwarded-For: 6.6.6.6` through Caddy -> the API saw the real client (Caddy overwrites
  the header); a forged header sent straight to the API from another container -> ignored (the API saw that
  container's own address). The rate limit keys on that address. Explained in deploy/README.md section 7.
- P4 (6 Dec) mobile speed. Lighthouse mobile is noisy on this Mac (same build: 76 / 90 / 91 / 95), so 3+ runs
  each. Before (median): performance ~90, TBT ~390 ms (260-1,170), LCP 0.8 s, accessibility 96. After, all 3
  runs: **performance 100, TBT 10-20 ms**, LCP 0.8 s, CLS 0, accessibility 96, best practices 100. (The 70 /
  5.7 s from 5 Dec was measured while the Docker stack was running: a busy CPU inflates TBT.)
  Bundle (JS the home page loads up front, gzip): **520 KB -> 233 KB**. Before, three.js (232 KB) and a chunk with
  three.js + GSAP + ScrollTrigger + Lenis (93 KB) loaded up front, because `LazyCanvas` imported
  react-three-fiber's Canvas statically. After: three.js only loads on desktop when a scene is near the screen
  (dynamic import, ssr: false, browser idle); GSAP/ScrollTrigger and Lenis load on demand; Lenis is off on touch
  devices. Lite mode (phone-sized or touch screen, reduced motion, Save-Data, <= 4 GB memory or <= 4 cores):
  hero poster (WebP, 19 KB phone / 97 KB desktop, captured from the 3D scene) with a CSS drift; Analyze/Compare
  show the visitor's own video in a CSS phone frame; desktop keeps the full 3D (poster fades out once the
  scene starts). `?3d=1` / `?3d=0` force either mode. Phone architecture diagram: vertical HTML flows instead of
  a sideways-scrolling SVG. Checked at 1440 and 390 px: no console errors, 3D on desktop, poster on the phone.
- P5 (6 Dec) specific tips. `serving/benchmarks.py` -> models/serving/hook_benchmarks.json (TRAIN split; top 30% vs
  bottom 30% by ECR). Used only where the groups really differ: editing pace (8.1 vs 1.0 cuts/min), first cut
  (5.0 vs 6.5 s), opening loudness (-17 vs -20 dB), silence in the first 3 s (2% vs 6%), title/description score
  (55 vs 42/100), a cut in the first 3 s (32% vs 22% of videos). Not used: brightness, motion, tempo, length.
  Data surprise: 45% of videos never cut, so strong hooks' typical first cut is 5.0 s, not ~1.5 s. Tips: one
  per top reason, lowering reasons first; `template` is now the default. Demo tips (rule-based):
  strong (79): title/description 42/100 vs 55/100 for strong hooks; keep the visual content (+27.9); good sign:
  first cut at 2.7 s (strong hooks by ~5.0 s). weak (9): visual content -29.6 -> open on your most striking
  image; title/description 42 vs 55; first cut at 19.7 s vs ~5.0 s -> cut sooner. Ollama rephrasing dropped
  every number (and flipped one meaning) -> new check: dropped numbers = rejected (problem 30).
- P6 (6 Dec) deploy guide: EBS root volume >= 30 GB gp3 (why, item by item); new section 1b on the AWS Free
  plan (up to $200 credits, 6 months; t4g.medium is NOT on the Free-tier-eligible list; the smallest eligible
  type with room for ~1.65 GB is **c7i-flex.large, 2 vCPU, 4 GB, x86**; the account is suspended when the plan
  ends, erased after 90 days without upgrading); budget alerts at $10 and $25; how to stop/start the instance;
  section 10: the parity kit (`python -m virallens.parity_kit build`, 10 val videos, 15 MB) copied to the
  server, the parity test run there, then the kit deleted on both machines (command tested here: 5 passed,
  mean 0.0047); section 11: push with `git -c credential.helper= push origin main` and a token.
- Website review (6 Dec, mentor's 17 items on the milestone-a screenshots), checked against the current site:
  - MUST 1 Results: "scored once" replaced by "the test set was looked at twice" (F 0.595, then E 0.609), with
    a link to the honest limits. 2 Hook score = SnapUGC ECR (probability of watching past the first 5 s, over
    2,000+ viewers, released as a rank) in the hero/problem/data copy, README, MODEL_CARD, DATA_CARD,
    INTERVIEW_PREP, learn/14. 3 "Most viewers decide..." -> "Many viewers swipe away in the first seconds"
    (site + rule-based tip). 4 Ablation: Whisper rows "tried, dropped (not reproducible on the server)", E
    highlighted (it already was) and tagged "the app", test value + CI under every label. 5 Compare headline
    follows the 12-point rule (`web/src/lib/compare.ts` + 3 node tests in CI; backend boundary test 11 vs 12).
    6 Diagram: "Tips: rule-based (local LLM optional)"; Features already had no Whisper. 7 15,929 test /
    15,930 val: already right everywhere. 8 Honest limits: same creator (0.581 on 596 videos), test set looked
    at twice, no silent videos, Whisper dropped, re-encoding robustness (n 20, 1.5 points, Spearman 0.991).
  - VISUAL 9 display line-height 0.95. 10 compare verdict above the phones. 11 "P%" -> an example "79".
    12 phone Problem cards: already fine since P4 (lite mode). 13 contrast scan of all 209 text elements at
    both widths: lowest 5.93:1 (was: dimmed diagram labels 1.46, disabled buttons 2.66, inactive steps).
    14 solid nav band + scroll-margin: every nav target's heading lands below the nav. 15 dead-links chart:
    yellow line removed, each bar labelled; ablation values at the bar ends. 16 hero 175 -> 140svh, Problem
    230 -> 190svh, How 420 -> 320svh, hero headline stays dimly visible: no empty frame left.
    17 `web/scripts/screenshots.js` waits until nothing moves (fonts, counters at `data-final`, animations,
    SVG transforms) and its last shot of a section is the section's end; the dead-links chart now plays once
    on view instead of following the scroll. 49 screenshots -> ~/Desktop/final-screens.zip.
- Website redesign (6 Dec, D0-D6; backend, model and API contract unchanged). D0 `docs/DESIGN.md` (concept,
  tokens with checked contrast, banned list). D1 shell: graphite tool pages and paper reading pages, nav with an
  Analyze | Compare switch, one-line footer, routes /, /analyze, /compare, /research, /about, /model-card,
  cross-fade page changes. D2 /analyze: controls left, report right; the first-5-seconds timeline made in the
  browser (filmstrip from video + canvas, waveform from Web Audio, silence by the server's -40 dB rule, markers
  from API values, draggable playhead), score with its 80% band, SHAP bars with signs, tips linked to reasons,
  similar-video stats, small print. D3 home: a made-up countdown clip on the 3D phone with the timeline in sync,
  an example report (the API's real analysis of that clip). D4 /compare: two timelines, one playhead, verdict by
  the 12-point rule. D5 /research (all of the old Data, Results and Limits text, 4 figures, 5 problem stories),
  /about, /model-card (MODEL_CARD.md copied into web/ by `web_data`, staleness test). D6 QA: Lighthouse mobile
  performance / accessibility 100/100 on / and /analyze (92/100 on /compare, 100/100 on the paper pages);
  contrast scan of 832 text elements in 8 page states, none below AA; no sideways scroll at 390 px;
  35 screenshots -> ~/Desktop/final-screens-v2.zip. gsap and motion removed; the one allowed video is now
  `web/public/media/countdown.mp4`.
## In progress / next
- LIVE since 6 Dec: website https://virallens-kappa.vercel.app (Vercel project "virallens", root directory
  web, redeploys on every push to main), API https://3-108-21-240.sslip.io/health (EC2 t4g.small, Arm,
  2 GB RAM + 4 GB swap, Ubuntu 24.04, Caddy + Let's Encrypt). Parity test on the server: 5 passed, mean
  0.00473, max 0.0217. Image build 4 min (peak 736 MB RAM). Analysis 12.4 s on the worker (16 s for the
  visitor), compare of two short clips 5.3 s. Idle: worker ~0.5-0.8 GB, api 44 MB, caddy 22 MB, postgres
  18 MB, redis 9 MB. The same AWS account runs another project's server (mineralaw-v1): never touch it.
- 6 Dec: permanent parity kit in parity-kit/ (git-ignored, 15 MB; passes with data/videos hidden: mean
  0.00473, max 0.0217), so data/videos (6.1 GB) can be deleted. Without it the parity test needs
  PARITY_DATA=parity-kit and the robustness test skips (it needs 20 original videos).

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
- Serving and shipping (6 Dec): parity on the Mac and in Docker (ffmpeg 9.1) mean 0.0047, max 0.022; robustness
  Spearman 0.991; backend image 3.67 GB (OrbStack, arm64), worker ~1.4 GB RAM; Lighthouse mobile (3 runs)
  performance 100, TBT 10-20 ms, LCP 0.8 s, accessibility 96; home-page JS up front 233 KB gzip (was 520 KB).

## Problems found (and what we did)
Numbered in the order they happened. *Learning* = the lesson to remember.

1. About 2/3 of Snapchat links were dead, more often for high-ECR videos -> downloaded from the Hugging Face
   mirror. *Learning:* missing data is rarely random; check who is missing before using the survivors.
2. The `.gitignore` pattern `data/` also hid `src/virallens/data/` -> anchored to `/data/`.
   *Learning:* a leading slash makes a gitignore pattern match only at the repo root.
3. `train_test_split(random_state=42)` put 4,466 of 4,500 subset videos in train (same random sequence as the
   subset sampling) -> split by a hash of Id. *Learning:* reusing one seed for two random steps can couple them.
4. Java 17 installed by Homebrew but not on PATH -> the Spark job sets JAVA_HOME itself.
5. Spark couldn't resolve this Mac's hostname -> bind the driver to localhost.
6. MLflow 3 refuses a plain folder store -> a local SQLite file in mlruns/.
7. LightGBM needed libomp -> `brew install libomp`.
8. The YouTube Trending archive answers automated requests with HTTP 403 -> the Spark job uses our own data.
9. Hand-made feature extraction took 1.9 h, not the estimated 30-45 min (about 6 s per video per worker) -> it
   saved progress in parts. *Learning:* time 20 items before estimating 4,500.
10. transformers 5 changed CLIP's `get_image_features` to return an object -> use its `pooler_output`.
    *Learning:* pin library versions; a major upgrade can change outputs silently.
11. CLIP frame grabbing ran at 0.3 videos/s (8 ffmpeg calls in a row per video) -> 4 threads, 0.6 videos/s.
12. D4 slowdown: on 4 Dec, Whisper saved only 848 videos in about 11 hours, in bursts with gaps of hours
    (parts at 01:43, then 09:02, then 11:22; the cause wasn't recorded: sleep or a stopped run are likely);
    resumed on 5 Dec with `caffeinate`, the other 3,652 took 52 min at 1.16 videos/s.
    *Learning:* run long jobs with nohup + caffeinate + a log, and check the rate in the first minutes.
13. The "3,652 Whisper" confusion: the resumed run printed "to do: 3652", which looked like 848 videos had no
    Whisper. It counts only what's left: all 4,500 have a Whisper run (891 without confident speech).
    *Learning:* a resumable job's counter means "remaining", not "total"; check the output table itself.
14. Postponed installs: the serving packages (FastAPI, Celery, torch, transformers, ...) were installed only after
    D4 finished, so the long job's environment didn't change under it; uv.lock was updated afterwards.
    *Learning:* don't change a Python environment while a long job is using it.
15. Empty pinned screenshots: element screenshots of pinned (scroll-locked) sections captured the empty spacer ->
    viewport screenshots after a slow scroll-through. *Learning:* screenshot what a visitor sees, not the DOM box.
16. 5 px chart text: the data-story chart's SVG scaled down on phones until its labels were about 5 px -> font sizes
    scale with the chart, and labels that would collide are hidden on phones (the caption says the same).
    *Learning:* check every chart at 390 px; SVG text shrinks with the drawing.
17. The 112 MB repo: screenshots plus unreachable data blobs from an earlier staging made `.git` 112 MB -> only ~6
    README screenshots tracked, history rewritten, `reflog expire` + `gc --prune=now`: now 3.2 MB.
    *Learning:* `git rm` doesn't shrink history; check `git count-objects -vH` before pushing.
18. Link-domain skew: `is_bolt_domain` was a top-5 SHAP feature, but it describes where the dataset hosted the
    file, and an upload has no link -> removed, text model retrained (val Spearman 0.388 -> 0.374).
    *Learning:* before training, ask of every feature "can the app compute this from an upload, the same way?"
19. Same creator across splits: near-duplicates just below the threshold (CLIP 0.95-0.97) are different videos by
    the same creator. The dataset has no creator Id -> measured (0.581 without look-alikes vs 0.609) and listed as
    a limit. *Learning:* a random split by item can leak through the person who made the items.
20. The parity test fed cleaned text: hashtags are counted before whitespace is stripped, so cleaned text lost one
    -> the test reads the raw CSV text (read-only), like a user's input. *Learning:* parity tests start from raw input.
21. Schedule overrun (5 Dec): the STOP pause and the Whisper investigation used most of the afternoon; T6-T10 moved
    to the evening (LONG RUN 5). *Learning:* a STOP rule costs time, but it caught a real serving problem.
22. Whisper not reproducible: on ~38% of videos Whisper fell back to random sampling (temperature 1.0), so stored
    transcripts differ from a re-run; and mlx-whisper is macOS-only, so a Linux server would get "no speech" for
    every upload -> speech dropped from the served model (+0.008 only); E served, F kept in the ablation.
    *Learning:* check that every model input can be recomputed identically, on the server's OS, before
    trusting its gain.
23. The PyTorch / FAISS / LightGBM process split: on macOS each brings its own OpenMP library. FAISS + LightGBM
    crashed (exit 139; `faulthandler` showed LightGBM), PyTorch + LightGBM hung forever at 0% CPU (`sample <pid>`
    showed an OpenMP barrier), and loading FAISS first in pytest protected small tests but crashed when loading the
    real model (the STOP) -> they never share a process: NumPy search in the app, PyTorch and the FAISS tests in
    child processes, and tests that check the app and training never load FAISS.
    *Learning:* a silent exit 139 is a native crash and 0% CPU forever is a wait; a workaround that "seems fine"
    isn't a fix.
24. The ffmpeg export hang: the robustness test's 1080p "phone export" sat at 100% CPU forever on a 5 s clip and
    ignored SIGTERM. Splitting the command into parts showed only one combination failed: ffmpeg 9.1's built-in AAC
    encoder at 48 kHz/192k on some files -> the Mac's AudioToolbox/VideoToolbox encoders, output capped with -t,
    exports made before the models load, 60 s timeout each. *Learning:* bisect a failing command by removing one
    option at a time; and make test inputs before the heavy part of the test.
25. The workflow-permission push: GitHub refused the push because the stored credential lacks the `workflow`
    scope needed to change `.github/workflows/ci.yml`, and `gh` wasn't logged in -> commits kept local until Manan
    fixes the login. *Learning:* CI files need extra token permission; check `gh auth status` before a release push.
26. The LLM tip leaked a field name ("... (effect_points: 27.9)") -> tips with field names or JSON brackets fall back
    to the rule-based tips (test). *Learning:* validate an LLM's output for form, not only for facts.
27. Docker on this Mac: no Docker Desktop (colima instead), no compose plugin, and a leftover Desktop credential
    helper in ~/.docker/config.json -> installed docker-compose and buildx with Homebrew and used a project-only
    Docker config (logs/docker_env.sh) instead of editing the user's. *Learning:* check `docker info` and
    `docker compose version` first; keep tool fixes local to the project.
28. CI red after Manan's push (5 Dec): pytest exited with code 2 (collection error). CI installs only the serving
    and dev packages; `test_serving_fast.py` imported `conformal_offset` from `models/final.py`, which pulls in
    MLflow, and a guard test imported the training scripts. On the Mac everything is installed, so it passed.
    -> `conformal_offset` moved to `models/evaluate.py`; the guard checks training scripts only where MLflow
    exists. Reproduced and verified in a fresh clone with CI's exact install
    (`uv sync --frozen --no-default-groups --group dev`). *Learning:* run CI's exact install locally before
    pushing; a full local environment hides missing-dependency bugs (same lesson as the Docker MLflow bug).
29. Hidden system libraries (6 Dec): replacing Debian's ffmpeg with a static build made LightGBM fail to load
    (`libgomp.so.1` missing) and OpenCV too (`libxcb`, `libGL`). Debian's ffmpeg package had been installing
    them as side effects, so the image only worked by accident. -> the 4 libraries are installed explicitly,
    and the build now imports every compiled package (cv2, LightGBM, torch, ...) so a missing library fails the
    BUILD, not the first upload. Found with `ldd` on every .so file in the image. *Learning:* list what you
    really depend on; "it works" can rest on something another package happened to install.
30. The LLM "rephrased" by deleting the specifics (6 Dec): asked only to rephrase the rule-based tips,
    llama3.2:3b turned "Your first cut comes at 19.7 s, while strong hooks tend to cut by about 5.0 s: try
    cutting sooner" into "Try cutting to a new shot sooner", and once wrote "... to lower your predicted
    hook". The old check only caught ADDED numbers. -> rephrasings must keep every number of the rule-based
    tips, else the rules are used; rules stay the server default. *Learning:* test a guard against what the
    model actually does, not only what you feared it would do; some failures (meaning flips) have no cheap check.
31. Invisible colours from Tailwind's `@theme inline` (6 Dec): hand-written CSS read `var(--color-muted)`,
    `--color-panel` and so on, but `inline` theme variables are put straight into the utility classes and
    never defined, so the waveform, the disabled button and the form fields had no colour. -> component CSS
    reads the surface variables (`--muted`, `--panel`, ...) instead. *Learning:* check a computed style in the
    browser when something is "just not there"; a missing CSS variable fails silently.
32. A 3D canvas that never appeared (6 Dec): the hero's `<video ref={el => ...}>` made a new function every
    render, so React detached and re-attached the element 60 times a second while the clip played, and the
    canvas that depends on it kept unmounting. -> a stable `useCallback` ref, and the hero in its own
    component so the playhead clock re-renders only that part. *Learning:* an inline callback ref runs on
    every render; make it stable when anything depends on it.
33. 8.6 s of blocked main thread on phones (6 Dec): Lighthouse scored the home page 64 because the looping clip
    re-rendered the whole timeline (10 frames, a 250-line waveform) every frame on a slow CPU. -> the timeline's
    fixed parts are memoised, and phones see the poster instead of autoplay (as the brief said): 100.
    *Learning:* measure on a throttled phone profile; a desktop never shows this.

