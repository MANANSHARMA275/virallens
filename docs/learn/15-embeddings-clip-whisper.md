# 15. Embeddings: CLIP for pictures, Whisper + MiniLM for speech

An **embedding** is a list of numbers that describes something, made so that similar things get similar
lists. "Similar" is measured with **cosine similarity**: 1 = pointing the same way, 0 = unrelated.

## What we computed for every downloaded video (`features/embeddings.py`)

| Embedding | Model | What goes in | Numbers out |
| --- | --- | --- | --- |
| `clip_all` | CLIP ViT-B/32 | 8 frames: 4 from the first 3 s, 4 spread over the rest, averaged | 512 |
| `clip_hook` | CLIP ViT-B/32 | only the 4 first-3-second frames, averaged | 512 |
| `asr` | Whisper (base, mlx build for the Mac GPU) → MiniLM | what is said, as text, then embedded | 384 |
| `has_speech` | | 1 if Whisper found confident speech | 1 |

- **CLIP** was trained on 400 million image–caption pairs to put a picture and its caption close together.
  So its picture embeddings capture *meaning* ("a dog on a beach"), not just colours.
- **Averaging frames** loses the *order* (a video that starts boring and ends exciting looks like the
  reverse). That's why we keep a separate hook-only average.
- **Whisper** turns speech into text. We drop segments where it isn't sure there is speech
  (`no_speech_prob ≥ 0.6`), because on music it tends to invent words. The transcripts stay in `data/`
  (never committed or printed); only their MiniLM embeddings are used.

## Three passes, one model in memory at a time

The Mac has 8 GB. Loading CLIP, Whisper and MiniLM together would crowd memory, so the script runs three
passes (CLIP → Whisper → MiniLM), freeing each model before the next. Each pass saves "parts" every few
dozen videos and skips videos already done, so a stopped run resumes where it left off.

## What went wrong, and the lessons

1. **Three videos have longer audio than picture.** A frame at "11.9 s" didn't exist because the picture
   stopped at 11.8 s while the sound ran to 73.8 s. Fix: place frames using the *video track's* length.
2. **The restarted run stalled for over 10 minutes before doing anything.** The line
   `[f for f in files if f.stem not in done("clip")]` calls `done()` once *per video*, and `done()` reads
   every part file: 4,500 videos × 142 files ≈ 640,000 file reads. A stack sample (`sample <pid>` on macOS)
   showed it stuck in Parquet metadata parsing. Fix: compute `done` once, before the loop.
   Lesson: in Python a function call inside a comprehension's condition runs on *every* item.
3. **"0.03 videos/s" was a false alarm.** The progress line divides by total elapsed time, and the Mac had
   slept for hours in the middle. The part files' timestamps showed the real speed (~1.1 videos/s).
   Running under `caffeinate -i` keeps the Mac awake.

## Reused by the app

The per-video steps are functions (`load_clip`, `clip_vectors`, `transcribe`) that both the batch passes
and the serving pipeline call, so an uploaded video is processed exactly like a training video.

## Questions you should be able to answer

1. What does a cosine similarity of 0.98 between two CLIP vectors tell you?
2. What do you lose by averaging 8 frame embeddings, and how does `clip_hook` partly fix it?
3. Why does `done()` inside the list comprehension make the start so slow?
