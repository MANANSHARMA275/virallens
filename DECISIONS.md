# Decisions

| Date | Decision | Why | Rejected |
| --- | --- | --- | --- |
| 1 Dec 2026 | Main dataset: SnapUGC (train_data.csv) | Real labels (ECR) measured from real Snapchat viewers | Predicting views: depends on followers and luck, not the video |
| 1 Dec 2026 | Only train_data.csv is used for training and testing; split 70/15/15 on Day 6 | val_data.csv has no ECR column (answers kept secret by the challenge) | Using val as the test set |
| 1 Dec 2026 | v1 predicts one score: the hook (ECR) | No watch-score (NAWP) column in the data | Two scores |
| 1 Dec 2026 | Try about 4,500 video links to get about 3,000 working videos | Some links are dead; check later whether dead links bias the data | Downloading everything |
| 1 Dec 2026 | OrbStack instead of Docker Desktop | Uses less RAM on an 8 GB Mac; same Docker commands | Docker Desktop |
| 2 Dec 2026 | Day 1 moves to Thu 3 Dec; finish Thu 17 Dec | Setup took longer than planned | Skipping setup steps |
| 2 Dec 2026 | Treat ECR as a rank (0–1 percentile); main metric is Spearman correlation; simplest baseline is "always predict 0.5" | ECR distribution is uniform (each tenth holds about 10% of videos), with ties, which means the labels were rank-normalised | Treating ECR as a raw share of viewers |
| 3 Dec 2026 | Use the Hugging Face mirror (tcm03/SnapUGC repos) as the video source | Snapchat links are 67.5% dead (404), and deaths are biased towards high-ECR videos (decile 9: 10% alive), so survivors would under-represent strong hooks. The mirror covers 100% of train Ids, and spot checks matched the originals | Surviving Snapchat links only |
| 3 Dec 2026 | Treat the mirror as research-use only | It's an unofficial re-upload, and the original states no license | Relying on the mirror's apache-2.0 label |
| 3 Dec 2026 | Pipeline order: [ingest, video_meta] -> Spark -> dbt -> features | dbt reads the Spark output (mart_decile_domain_stats), so Spark must run first or dbt would use stale numbers | ingest -> dbt -> Spark -> features (as first planned) |
| 3 Dec 2026 | Spark job runs on our own SnapUGC tables, not the YouTube Trending archive | The archive's site answers automated requests with HTTP 403, so its license and files couldn't be checked or downloaded by script | Downloading the archive by hand |
| 3 Dec 2026 | Assign train/val/test from a hash of each Id (seed 42, stratified by decile) | train_test_split(random_state=42) reused the same random sequence as the subset sampling, putting 4,466 of 4,500 subset videos in train | train_test_split with seed 42; changing only the seed |
| 5 Dec 2026 | Models the app uses are trained without `is_bolt_domain` | It describes the Snapchat download link (which CDN served it); an uploaded video has no link, so the app could never compute it: using it would be training-serving skew by design | Keeping it and setting it to 0 for uploads |
| 5 Dec 2026 | The app reuses the training feature functions; a slow test compares app features with stored training features for one known video | Re-implementing features for serving is the classic source of silent skew | A separate "serving" feature module |
| 5 Dec 2026 | Job results stored in our own Postgres `jobs` table, not Celery's result backend | One place for status, result and error that the API can query by id, and that survives worker restarts | Celery result backend in Redis |
| 5 Dec 2026 | Compare says "too close to call" when the two 80% ranges overlap by 75% or more (intersection over union) | With ranges this wide, a small point difference is inside the model's uncertainty; saying "A wins" would overclaim | Always naming a winner; a fixed point-difference threshold |
| 5 Dec 2026 | LLM tips: local Ollama `llama3.2:3b` by default, any OpenAI-compatible API as an option, rule-based template as the fallback; every number in the tips must appear in the input | Free and private by default; the number check catches invented facts; the app works with no LLM at all | Requiring a paid API; trusting the prompt alone |
| 5 Dec 2026 | Website: Next.js + React Three Fiber + GSAP instead of Streamlit; Streamlit stays as an internal debug dashboard | A public demo needs a custom, fast, accessible front end; Streamlit is great for internal data views | Streamlit as the product UI |
| 5 Dec 2026 | Dependencies split: core (the app) vs `research` group (Spark, dbt, MLflow, Streamlit, Whisper); PyTorch from the CPU-only index on Linux | Keeps the Docker image lean; the default Linux PyTorch wheels carry ~2 GB of unused GPU libraries | One dependency list for everything |
| 5 Dec 2026 | Commit one video, `web/public/media/hook-loop.mp4` (759 KB), as an exact-path exception to the "no videos in git" rule; a test fails if git tracks any other .mp4/.mov/.webm/.mkv/.avi | It is our own code-drawn 4 s countdown (no dataset footage, OFL fonts only), and Vercel and the web Docker image build from the repo; the generator script stays so it can be remade | Regenerating it in every build (downloads fonts at build time, slower, can fail offline); a wildcard exception |
| 5 Dec 2026 | A production build on Vercel (`VERCEL_ENV=production`) fails while `site.json` says `"placeholder": true` | Placeholder numbers can never reach the live site by accident; local, CI, Docker and preview builds still work | Relying on remembering to regenerate the file |
| 5 Dec 2026 | Only ~6 README screenshots are tracked (`docs/screenshots/*.png`); full review sets stay local in git-ignored subfolders and are zipped for review | Keeps the public repo small (54 PNGs would add ~5.6 MB to history forever) | Committing every review screenshot |
| 5 Dec 2026 | Near-duplicates (CLIP cosine > 0.97): leave the val/test member of each cross-split pair out of evaluation (test member for a val-test pair), applied inside `load_splits()` for every model; STOP for a human decision above 1% of val or test | Removes the leak's effect on the scores without retraining; one place keeps the filtered sets identical everywhere. Result: 7 pairs, 1 cross-split (val-test), 1 test video dropped | Moving whole groups into one split (old `--fix`: changes training data); dropping both members; a lower threshold (0.95-0.97 pairs are same-creator, different videos) |
| 5 Dec 2026 | Remove every feature that depends on hosting or encoding (`is_bolt_domain`, `fps`); normalise uploads to the training videos' format (≤480 px wide, ≤30 fps, H.264 Main + AAC 44.1 kHz) before computing features; files already in that format are not re-encoded | The model must see an upload the way it saw the dataset videos; the audit below lists every feature | Keeping the features (better offline score that the app could never reproduce); re-encoding every upload (would break exact parity with the stored features) |
| 5 Dec 2026 | App look-alike search: exact cosine search in NumPy over 3,136 train-split vectors; FAISS only in the offline near-duplicate scan | On macOS, faiss and LightGBM each bring their own OpenMP library; loaded in one process, LightGBM segfaults (exit 139). 3,136 x 512 is a 6 MB matrix: exact search takes about 1 ms | FAISS in the app (the crash); setting KMP_DUPLICATE_LIB_OK (hides the clash, doesn't fix it) |

## Train/serve skew audit (5 Dec 2026)

Every feature any model uses, and whether an uploaded file gets it computed **identically** to a training video.
"Same function" = the app calls the training code itself (`serving/pipeline.py`), never a copy.

| Feature(s) | Source | Identical for an upload? | Notes |
| --- | --- | --- | --- |
| `has_title`, `has_description`, `title_length`, `description_length`, `title_word_count`, `hashtag_count` | title + description | Yes: same `ingest.clean` + `tabular.build` | The dataset replaced every `#` with a space; the app does the same first (test: hashtags counted like the dataset) |
| TF-IDF (20k words/pairs), MiniLM text vector | title + description | Yes: same `combined_text`, same fitted TF-IDF file, same MiniLM model | TF-IDF fitted on train text only |
| `text_score` (text model's prediction, input to the video models) | the two above | Yes: full text model, like val/test rows | Train rows use out-of-fold scores, so the input isn't over-trusted |
| `duration_s`, `is_vertical` | video stream | Yes | Rotation flag applied (phones store portrait as landscape + flag) |
| `cuts`, `cuts_per_min`, `cuts_first3s`, `seconds_to_first_cut` | PySceneDetect | Yes after normalising | Cut sensitivity depends on resolution -> uploads scaled to 480 px wide |
| `motion`, `motion_first3s`, `brightness`, `brightness_first3s`, `contrast_first3s` | 128 px grey frames at a fixed sample rate | Yes after normalising | Resolution-independent by design; compression shifts them slightly -> same codec |
| `has_audio`, loudness (3), silence (2), `tempo_bpm` | 16 kHz mono audio | Yes after normalising | Resampled to 16 kHz either way; same AAC encoding |
| CLIP (`clip_all`, `clip_hook`, 8 frames -> PCA) | video frames | Yes: same `video_frames` + `clip_vectors` + PCA file | Frames placed by video-track length (fix from D4) |
| Whisper speech vector, `has_speech` | audio | Yes: same `speech_or_empty` + MiniLM + PCA file | No sound -> empty transcript -> zero vector, `has_speech = 0` |
| **Removed:** `is_bolt_domain` | download link domain | **No: an upload has no link** | Hosting, not content |
| **Removed:** `fps` | container/encoding | **No: a phone exports 24/30/60 fps** | Encoding, not content |
| Never used: `width`, `height`, `file_size_bytes`, bitrate, codec, container, `Download_link` | file / hosting | n/a | Listed so nobody adds them later |
