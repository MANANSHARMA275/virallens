# 03 — Video metadata with ffprobe

## 1. What we did
We wrote `src/virallens/data/video_meta.py`, which runs `ffprobe` on each of the 4,500 downloaded videos and saves
duration, width, height, frames per second, whether there is an audio track, and file size to
`data/parquet/video_meta.parquet`. All 4,500 files were readable. 99.8% are vertical (4,489), durations run from
5.0 s to 73.8 s (median 9.6 s), every video has an audio track, and the typical size is 480x852 at 30 fps, about 1 MB.

## 2. Why we did it
These are the cheapest facts about a video: they take a fraction of a second to read and need no machine learning.
They feed the warehouse (`dim_video_media`), the EDA (duration buckets, orientation), and later the models.
They also check the download: a corrupted file would show up here as "unreadable".

## 3. How it works
1. `FFPROBE_CMD` asks ffprobe for the format (duration, size) and each stream's type, width, height and frame rate,
   plus any **rotation** flag, as JSON.
2. `probe(path)` runs ffprobe for one file, parses the JSON, and:
   - finds the video stream (if none, it records an error);
   - swaps width and height when the rotation is 90 or 270 degrees (phones often store videos sideways with a
     "rotate" flag, so without this a vertical video would look horizontal);
   - turns frame rates like `30000/1001` into 29.97;
   - sets `has_audio` if any stream is audio.
   Any problem (timeout, bad JSON, missing stream) becomes an error row instead of a crash.
3. `main()` probes 4 files at a time with a thread pool (ffprobe is a separate program, so threads really do run in
   parallel), saves readable rows to Parquet sorted by Id, and unreadable ones to `video_meta_errors.csv`.

## 4. New concepts
- **Metadata**: data about data. Example: a video's duration and resolution, not its pixels.
- **ffprobe**: the ffmpeg tool that reads a media file's header. Example: 4,500 files in about 4 minutes.
- **Container vs stream**: an .mp4 file (container) holds separate streams. Example: one video stream and one audio stream.
- **Frame rate (fps)**: pictures per second. Example: median 30 fps; `30000/1001` means 29.97.
- **Rotation flag**: a note in the file saying "display this turned by 90°". Example: we swap width and height when we see it.
- **Orientation**: vertical (taller than wide), horizontal, or square. Example: 4,489 vertical, 1 horizontal, 10 square.

## 5. What could go wrong, and how the code handles it
| Problem | How it's handled |
| --- | --- |
| Corrupt or half-downloaded file | ffprobe fails; logged in `video_meta_errors.csv` (0 this time). |
| File with no video stream | Logged as "no video stream". |
| Sideways-stored phone video | Rotation flag read; width and height swapped. |
| Frame rate given as a fraction or `0/0` | Parsed safely; falls back to `r_frame_rate`. |
| A file that hangs ffprobe | 30-second timeout per file. |
| Different order on each run | Rows sorted by Id before saving. |

## 6. Interview questions
1. **Why read metadata before doing any heavy video processing?** It is cheap, catches broken files early, and gives simple features (duration, orientation) for free.
2. **Why do rotated videos matter?** The stored width and height can be swapped relative to what viewers see; ignoring the rotation flag would mislabel vertical videos as horizontal.
3. **Why threads here, when Python has the GIL?** The work happens in a separate ffprobe process; Python threads only wait for it, so 4 threads give about 4x speed.
4. **What does "every video has an audio track" not tell you?** Whether the track contains sound; it could be silence. The audio features measure that.
5. **Every duration is at least 5.0 s. What might that mean?** The dataset was probably filtered to clips of 5 s or more, so our models never see shorter ones.
