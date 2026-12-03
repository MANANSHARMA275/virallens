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
