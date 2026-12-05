# 14 — Handcrafted video and audio features

## 1. What we did
For each of the 4,500 downloaded videos we measured 21 simple things a person could describe, like "how soon
is the first cut?", "is the start silent?" or "how much moves on screen?". The work ran in 4 parallel worker
processes, saved progress every 250 videos, and wrote one table: `data/features/handcrafted.parquet`.
Result: **4,500 videos, 0 errors, 1.9 hours**. Only one value is missing: one video's audio ends within its
first 3 seconds, so its `loudness_db_rest` and `loudness_jump_db` have nothing to measure.

## 2. Why we did it
Text only tells us what the uploader *wrote*. The hook happens in the video itself: the first seconds of picture
and sound. Handcrafted features are easy to explain ("silent starts do worse"), cheap to compute, and give a
baseline for the deep-learning embeddings (CLIP, Whisper) to beat.

## 3. How it works
**`src/virallens/features/video.py`**
1. `probe()` asks ffprobe for duration, fps, width and height.
2. `grey_frames()` asks ffmpeg for small greyscale frames (5 per second, 128 px wide) as raw bytes through a pipe.
   That's enough to see motion and brightness and uses little memory.
3. `motion()` is the average change between consecutive frames: 0 for a still image, high for shaky or fast footage.
4. `scene_cuts()` uses PySceneDetect's ContentDetector to find hard cuts. From those we get `cuts`, `cuts_per_min`,
   `cuts_first3s` and `seconds_to_first_cut`.
5. Brightness and contrast are measured for the whole video and for the first 3 s.

**`src/virallens/features/audio.py`**
1. ffmpeg decodes the sound to 16 kHz mono numbers (capped at 90 s).
2. Loudness (in dB) for the first 3 s and for the rest, and the jump between them.
3. `silence_share`: the share of ~64 ms windows (stepping every ~32 ms) quieter than -40 dB, overall and in the first 3 s.
4. `tempo_bpm` from librosa's beat tracker.

**`src/virallens/features/handcrafted.py`** runs both on every video with `multiprocessing.Pool(4)`.
- `maxtasksperchild=200` restarts each worker after 200 videos, so any slowly leaking memory gets freed.
- Results are saved in parts of 250. A restart skips videos already done.
- A video that fails is written to `handcrafted_errors.csv` instead of stopping the run.

**First look (Spearman with ECR, train split only, 3,136 videos):**

| Feature | Spearman |
| --- | --- |
| silence_share_first3s | **-0.18** |
| seconds_to_first_cut | -0.16 |
| silence_share (whole video) | -0.09 |
| motion_first3s | -0.07 |
| loudness_db_first3s | **+0.15** |
| cuts | +0.15 |
| cuts_per_min | +0.13 |
| fps | +0.11 |
| contrast_first3s | +0.11 |
| duration_s, tempo_bpm, brightness | about 0 |

The "first 3 seconds" features are among the strongest: a silent or slow start goes with a lower hook score,
and a loud start with quick cuts goes with a higher one. That fits what ECR measures. Each feature is weak
on its own (|r| below 0.2), so the model has to combine them.

## 4. New concepts
- **Handcrafted feature**: a measurement a person designs, with a clear meaning. Example: seconds to the first cut.
- **Scene cut detection**: finding frames where the picture changes completely. Example: PySceneDetect's ContentDetector.
- **Frame difference (motion)**: average pixel change between frames. Example: 0.08 on a 0-1 scale.
- **dB (decibels)**: a log scale for loudness. Example: -20 dB is a normal level, below -40 dB counts as silence here.
- **Sample rate**: audio numbers per second. Example: 16,000 (16 kHz), which is plenty for speech.
- **Pipe**: streaming a program's output straight into Python with no temporary file. Example: ffmpeg's raw frames.
- **multiprocessing.Pool**: several Python processes sharing a list of jobs. Example: 4 workers.

## 5. What could go wrong, and how it's handled
| Problem | How it's handled |
| --- | --- |
| A broken video crashes the run | Each video is in a try/except, and failures are logged to a CSV (0 this time). |
| The run stops halfway (sleep, crash) | Parts of 250 are saved, and restarts skip finished videos. |
| Memory grows over hours | Small grey frames, audio capped at 90 s, workers restarted every 200 videos. |
| Too many processes on 8 GB | 4 workers at most, and nothing else heavy running. |
| ffmpeg guesses the frame size wrongly | The height is computed and passed explicitly, so the byte count is always known. |
| A feature is constant (has_audio = 1 for all) | Skipped in correlations; carries no information. |
| Reading correlation as cause | Silent starts *go with* a lower ECR; they may not *cause* it. |

## 6. Interview questions
1. **Why compute features for the first 3 seconds separately?** ECR measures whether people keep watching past the first 5 seconds, so the start should matter most. The data agrees: first-3s silence is the strongest single feature.
2. **Why multiprocessing rather than threads here?** Most of the Python work (numpy, PySceneDetect, librosa) holds Python's GIL, so threads would mostly take turns. Separate processes run truly in parallel.
3. **Why greyscale, 128 px, 5 fps?** Motion, cuts and brightness don't need colour or full resolution. It's about 100x less data, so it's faster and uses little memory.
4. **One video's `loudness_db_rest` is missing. Should you fill it with 0?** No: 0 dB means "very loud". Leave it as NaN; LightGBM handles missing values by learning which side of a split they go to.
5. **Each feature correlates below 0.2 with ECR. Are they useless?** No. Weak signals can add up in a model, and they're measured on a different source (the video) from text, so they can add new information.
