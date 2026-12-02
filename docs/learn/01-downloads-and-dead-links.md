# 01 — Downloads and dead links

## 1. What we did
We wrote a downloader (`src/virallens/data/download.py`) that picks 4,500 training videos,
450 from each ECR decile, and downloads them from the Snapchat links in `train_data.csv`.
We tested it on 20 and then 200 videos. Only about 1 in 3 links still work (all failures were
HTTP 404), and the dead links are not random: high-ECR videos die more often.
So we checked a Hugging Face mirror of SnapUGC, found that it holds every training video,
and confirmed that its files are identical to the Snapchat originals.

## 2. Why we did it
The model will eventually look at the videos themselves, so we need the files.
Testing small first (20, then 200) told us the links were mostly dead *before* spending an hour
on 4,500 requests. Checking *which* videos fail matters as much as *how many*: if the videos
we keep are mostly low-hook ones, a model trained on them would learn a skewed picture.

## 3. How it works (the downloader, step by step)
1. **`pick_candidates()`** reads only the `Id` and `ECR` columns (saves memory), splits ECR into
   10 equal-sized groups with `pd.qcut`, and takes 450 random rows from each with `random_state=42`.
   It shuffles the result and saves it to `data/subset_candidates.csv`. If that file already exists,
   it is reused, so every run works on the *same* 4,500 videos.
2. **`attach_links()`** looks up each candidate's link in the raw CSV. Links are not copied into the
   candidates file, which keeps the raw links in one place only.
3. **`run()`** removes videos already on disk (and, with `--skip-tried`, videos already in the log).
   With `--limit N` it takes N/10 videos from each decile, so a test covers every hook level evenly.
4. **`download_one()`** runs in one of 4 worker threads:
   - it asks for the file with a timeout (10 s to connect, 60 s between data chunks),
   - on 404/403 it gives up at once (a dead link stays dead),
   - on a timeout, connection error or 5xx server error it waits and retries, up to 2 more times,
   - it writes to `{Id}.mp4.part` and renames to `{Id}.mp4` only when the download is complete.
   It always *returns* a result row instead of raising an error.
5. **`_record()`** runs in the main thread only, appends one row per attempt to
   `data/videos/download_log.csv`, and prints progress every 100 videos.
6. Before each new download it checks free disk space and stops starting new downloads below 25 GB.

The Hugging Face check used `HfApi().list_repo_files()` to list the files in 5 dataset repos
without downloading them, took the Id from each file name, matched Ids against `train_data.csv`,
then downloaded 5 videos with `hf_hub_download()` and opened each with `ffprobe`.

## 4. New concepts
- **HTTP status code**: a number the server sends back. 200 = OK; 404 = "not found" (our dead links); 5xx = server trouble. Example: 135 of our 200 test links returned 404.
- **Stratified sample**: picking the same number from each group. Example: 450 videos from each ECR decile.
- **Decile**: one of 10 equal-sized groups after sorting. Example: decile 9 = the 10% of videos with the highest ECR.
- **Idempotent**: running it twice gives the same result as running it once. Example: re-running the downloader skips the videos already on disk.
- **Thread pool**: a few workers that do tasks at the same time. Example: 4 downloads at once, because most of the time is spent waiting for the network.
- **Timeout**: the longest we wait before giving up. Example: `timeout=(10, 60)`, so a stuck server can't freeze the run.
- **Retry with backoff**: try again, waiting longer each time. Example: wait 2 s, then 4 s, after a timeout.
- **Atomic write (`.part` then rename)**: a file only appears under its final name once complete. Example: a crash mid-download leaves `x.mp4.part`, never a broken `x.mp4`.
- **Survivorship bias**: studying only what "survived" gives a skewed view. Example: low-ECR links survive more often (40%) than top-decile links (10%).
- **Mirror**: a copy of a dataset hosted somewhere else. Example: `tcm03/SnapUGC*` on Hugging Face.
- **ffprobe**: a tool (from ffmpeg) that reads a video's details without playing it. Example: duration 28.1 s, 480x854, video + audio streams.

## 5. What could go wrong, and how the code handles it
| Problem | How it's handled |
| --- | --- |
| Dead link (404) | Logged as `failed` with the code; no retry; the run continues. |
| Slow or stuck server | Timeout, then up to 2 retries with a growing wait. |
| Crash halfway through a file | Only `.part` files are partial; they are never counted as videos. |
| Running the script twice | Videos on disk are skipped; the candidate list is reused. |
| Two threads writing the log at once | Only the main thread writes the log. |
| Disk filling up | New downloads stop below 25 GB free. |
| Any unexpected error | Caught per video, logged with its type and message. |
| Mirror is unofficial | We checked that copies match the originals exactly (same duration, size, resolution and fps). |

## 6. Interview questions
1. **Why test on 20, then 200, before downloading 4,500?**
   Small tests are cheap and surface problems early. 20 showed the links were mostly dead; 200 gave
   a reliable rate (32.5%) and showed the failure pattern by decile.
2. **The success rate is 32.5%. Why isn't that the whole story?**
   *Which* videos fail matters. Success was 40% in low deciles but 10% in the top decile, so the
   surviving videos would under-represent strong hooks: survivorship bias.
3. **Why not retry a 404?**
   404 means the file no longer exists; asking again gets the same answer and only adds load.
   Retries are for temporary problems: timeouts and 5xx errors.
4. **Why write to a `.part` file first?**
   So an interrupted download can never be mistaken for a complete video, which keeps the
   "skip existing files" rule safe.
5. **How would you check that a third-party mirror is trustworthy?**
   Match its Ids to the official list, then compare files you can get from both sources
   (duration, resolution, frame rate, size, or a checksum), and check that the files open.
