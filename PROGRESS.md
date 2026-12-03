# Progress

## Done
- Day 0: project structure, Python setup, first decisions.
- Day 1 / Task 0: first-look notebook (`notebooks/01_first_look.ipynb`); outputs show only Id and ECR.
- Task 1 (part): downloader written (`src/virallens/data/download.py`), tested on 220 Snapchat links;
  Hugging Face mirror checked. Learning note: `docs/learn/01-downloads-and-dead-links.md`.
- 3 Dec: decided to use the Hugging Face mirror (DECISIONS.md). `download.py` now has `--source hf|snap` (default hf).
  HF 20-video test: 16/16 ok (4 already on disk). Full 4,500 run started.
- Task 4: `src/virallens/data/ingest.py` writes data/parquet/train.parquet (106,192 rows, 11 columns) and
  val.parquet (6,000 rows, 9 columns). Two runs give identical checksums. Note: `docs/learn/04-ingest-to-parquet.md`.

## Key numbers
- train_data.csv: 106,192 rows; val_data.csv: 6,000 rows; no duplicate Ids; no Ids shared between files.
- ECR is uniform on 0-1 (rank-normalised); 544 rows (0.5%) are exactly 0.
- Subset candidates: 4,500 Ids (450 per ECR decile, seed 42) in data/subset_candidates.csv.

### Snapchat links (original Download_link)
- 20-video test: 4 ok / 16 failed (20%).
- 200-video test (20 per decile, new links): **65 ok / 135 failed (32.5%)**. Every failure was HTTP 404.
- Success by ECR decile (0 = lowest hook ... 9 = highest), 20 tried each:
  0: 40%, 1: 35%, 2: 40%, 3: 45%, 4: 30%, 5: 55%, 6: 25%, 7: 20%, 8: 25%, 9: 10%.
- ECR of ok vs failed: ok mean 0.422 / median 0.414; failed mean 0.535 / median 0.542.
- => Dead links are **biased**: high-hook videos disappear more often.

### Hugging Face mirror (tcm03/SnapUGC, _0, _1, _2, _3)
| Repo | .mp4 files | Ids in train | Ids in val |
| --- | --- | --- | --- |
| tcm03/SnapUGC | 9,873 | 9,737 | 0 |
| tcm03/SnapUGC_0 | 30,374 | 26,529 | 1,491 |
| tcm03/SnapUGC_1 | 30,372 | 26,552 | 1,492 |
| tcm03/SnapUGC_2 | 30,372 | 26,559 | 1,491 |
| tcm03/SnapUGC_3 | 30,372 | 26,552 | 1,526 |
- 131,363 .mp4 files, 121,506 unique Ids. **All 106,192 train Ids are present (100%)**, about 10,619 per decile.
  All 4,500 candidates are present.
- 5 videos whose Snapchat link was dead (deciles 0, 2, 5, 7, 9) downloaded from the mirror; all 5 open in ffprobe
  (5-58 s, 480 wide, video + audio).
- 2 videos downloaded from both sources are identical (same duration, resolution, fps and size).
- Mirror size: about 1.5-2.4 MB per video, so 4,500 videos is about 7-11 GB.
- License: tcm03/SnapUGC says apache-2.0, but it is a third-party re-upload; the original dataset states no license.
  Treat as research use only.

### Ingest (Task 4)
- After cleaning: 37.4% of train rows have a title, 42.6% a description (3 whitespace-only titles became null).
- No '#' anywhere in the text: the '#' signs were replaced by spaces. hashtag_count is estimated from that
  spacing pattern: 30.8% of rows have at least one, max 22.
- Title length (when present): median 48 characters, max 453.

## Problems found
- About 2/3 of Snapchat links are dead, and more so for high-ECR videos (survivorship bias).
- The mirror is unofficial (uploaded by a third party), so we rely on our own checks that its files match.
- Hugging Face warns about unauthenticated requests (lower rate limits). A token is optional; not set.

## Next task
- Decide the video source (recommended: Hugging Face mirror), then download the 4,500 candidates
  (Task 1, full run) and go on with Task 2 (bias check + data card).
