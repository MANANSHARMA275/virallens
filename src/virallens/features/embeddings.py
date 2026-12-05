"""Learned embeddings for each downloaded video: CLIP (pictures) and Whisper + MiniLM (speech).

Run:
    uv run python -m virallens.features.embeddings              # all three passes (resumes if stopped)
    uv run python -m virallens.features.embeddings --limit 16   # quick test

Three separate passes, so only one model is in memory at a time (8 GB Mac):
  1. clip:       8 frames per video (4 from the first 3 s, 4 spread over the rest) -> CLIP ViT-B/32
                 -> clip_all (average of all 8 frames) and clip_hook (average of the 4 first-3-s frames)
  2. whisper:    speech -> text with a small Whisper model (mlx-whisper on Apple Silicon)
  3. transcript: transcript -> MiniLM embedding (zeros when nobody speaks)
Each pass saves parts as it goes and skips videos already done.

Writes data/features/embeddings.parquet: Id, clip_all_0..511, clip_hook_0..511, asr_0..383, has_speech.
Transcripts themselves go to data/features/transcripts.parquet (data/, never committed or printed).
"""

from __future__ import annotations

import argparse
import gc
import io
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
VIDEO_DIR = ROOT / "data" / "videos"
FEATURES_DIR = ROOT / "data" / "features"
PARTS = FEATURES_DIR / "embeddings_parts"
OUT = FEATURES_DIR / "embeddings.parquet"
TRANSCRIPTS = FEATURES_DIR / "transcripts.parquet"
ERRORS = FEATURES_DIR / "embeddings_errors.csv"

CLIP_MODEL = "openai/clip-vit-base-patch32"
WHISPER_MODEL = "mlx-community/whisper-base-mlx"
HOOK_SECONDS = 3.0
VIDEOS_PER_BATCH = 32  # 32 videos x 8 frames = 256 images per CLIP batch
FRAME_WORKERS = 4  # parallel ffmpeg frame grabs (8 GB RAM: keep it small)


# ---------------------------------------------------------------------------
# Frames
# ---------------------------------------------------------------------------
def frame_times(duration: float) -> list[float]:
    """4 times inside the first 3 s, then 4 spread evenly over the rest (or the hook again if the video is short)."""
    hook_end = min(HOOK_SECONDS, duration)
    hook = [hook_end * (i + 0.5) / 4 for i in range(4)]
    if duration > HOOK_SECONDS + 1:
        rest = [HOOK_SECONDS + (duration - HOOK_SECONDS) * (i + 0.5) / 4 for i in range(4)]
    else:
        rest = hook  # too short to have a "rest": reuse the hook frames
    return hook + rest


def grab_frame(path: Path, t: float):
    """One frame at time t as a PIL image (224 px on the short side, which CLIP expects anyway)."""
    from PIL import Image

    # Some files report a longer duration than their video track really has (e.g. the audio runs on),
    # so a late time can land after the last frame. Then try a bit earlier, and finally halfway.
    for when in (t, max(0.0, t - 1.0), max(0.0, t - 3.0), t / 2):
        # -ss before -i = fast seek to the nearest keyframe, then decode forward to the time.
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            f"{when:.3f}",
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-vf",
            "scale='if(gt(iw,ih),-2,224)':'if(gt(iw,ih),224,-2)'",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-",
        ]
        data = subprocess.run(cmd, capture_output=True, timeout=60, check=True).stdout
        if data:
            return Image.open(io.BytesIO(data)).convert("RGB")
    raise ValueError(f"no frame at {t:.2f}s or earlier")


def video_frames(path: Path):
    """All 8 frames of one video, or the exception if it can't be read (so one bad video doesn't stop a batch)."""
    try:
        return [grab_frame(path, t) for t in frame_times(duration_of(path))]
    except Exception as e:
        return e


def duration_of(path: Path) -> float:
    """Length of the VIDEO track. A file's overall duration can be longer (one video here has 11.8 s of
    picture but 73.8 s of audio), and frames past the end of the picture don't exist."""
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=duration:format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    ).stdout
    values = [float(v) for v in out.split() if v not in ("", "N/A")]
    return values[0]  # stream duration comes first; the format duration is the fallback


def device() -> str:
    import torch

    return "mps" if torch.backends.mps.is_available() else "cpu"


# ---------------------------------------------------------------------------
# Per-video building blocks, shared by the batch passes below AND the serving pipeline
# (virallens.serving.pipeline), so a new video goes through exactly the same steps as training.
# ---------------------------------------------------------------------------
def load_clip(dev: str | None = None):
    """CLIP model + its image preprocessor, ready for inference."""
    from transformers import CLIPModel, CLIPProcessor

    dev = dev or device()
    model = CLIPModel.from_pretrained(CLIP_MODEL).to(dev).eval()
    proc = CLIPProcessor.from_pretrained(CLIP_MODEL)
    return model, proc, dev


def clip_vectors(images: list, n_videos: int, model, proc, dev: str) -> tuple[np.ndarray, np.ndarray]:
    """8 frames per video (in order) -> (clip_all, clip_hook), each of shape (n_videos, 512), length 1."""
    import torch

    with torch.no_grad():
        pix = proc(images=images, return_tensors="pt")["pixel_values"].to(dev)
        emb = model.get_image_features(pixel_values=pix)
        # transformers 5 returns an output object whose pooler_output is the projected
        # 512-number image embedding; older versions returned that tensor directly.
        emb = getattr(emb, "pooler_output", emb)
        emb = torch.nn.functional.normalize(emb, dim=-1).cpu().numpy().reshape(n_videos, 8, -1)
    # Average the frame vectors, then re-normalise so every video vector has length 1.
    clip_all = emb.mean(axis=1)
    clip_hook = emb[:, :4].mean(axis=1)
    clip_all /= np.linalg.norm(clip_all, axis=1, keepdims=True)
    clip_hook /= np.linalg.norm(clip_hook, axis=1, keepdims=True)
    return clip_all, clip_hook


def transcribe(path: str | Path) -> dict:
    """Speech -> {"transcript", "language"}. Raises if the file can't be read (callers decide what to do)."""
    import mlx_whisper

    # condition_on_previous_text=False: stops Whisper repeating itself on music or silence.
    r = mlx_whisper.transcribe(str(path), path_or_hf_repo=WHISPER_MODEL, verbose=None, condition_on_previous_text=False)
    segs = r.get("segments", [])
    # Keep only segments Whisper is fairly sure contain speech; music often yields made-up words.
    text = " ".join(s["text"].strip() for s in segs if s.get("no_speech_prob", 0) < 0.6).strip()
    return {"transcript": text, "language": r.get("language", "")}


def speech_or_empty(path: str | Path) -> dict:
    """Transcript, or an EMPTY one when there's no usable audio or Whisper fails.

    Training (whisper_pass) and the app (serving.pipeline) both call this, so a video without sound is
    filled the same way everywhere: empty transcript -> all-zero speech embedding, has_speech = 0.
    "No audio" uses the same rule as audio_features: under half a second of decodable sound.
    """
    from virallens.features.audio import SR, load_audio

    if len(load_audio(path)) < SR // 2:
        return {"transcript": "", "language": "", "error": "no audio track"}
    try:
        return transcribe(path)
    except Exception as e:
        return {"transcript": "", "language": "", "error": f"{type(e).__name__}: {str(e)[:200]}"}


# ---------------------------------------------------------------------------
# Part files: save progress per pass, skip what's done
# ---------------------------------------------------------------------------
def done(pass_name: str) -> set[str]:
    ids = set()
    for p in PARTS.glob(f"{pass_name}_*.parquet"):
        ids |= set(pd.read_parquet(p, columns=["Id"])["Id"])
    return ids


def save(pass_name: str, df: pd.DataFrame) -> None:
    n = len(list(PARTS.glob(f"{pass_name}_*.parquet")))
    df.to_parquet(PARTS / f"{pass_name}_{n:04d}.parquet", index=False)


def log_error(video_id: str, stage: str, e: Exception) -> None:
    pd.DataFrame([{"Id": video_id, "stage": stage, "error": f"{type(e).__name__}: {str(e)[:200]}"}]).to_csv(
        ERRORS, mode="a", header=not ERRORS.exists(), index=False
    )


def load_pass(pass_name: str) -> pd.DataFrame:
    parts = sorted(PARTS.glob(f"{pass_name}_*.parquet"))
    return pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True).drop_duplicates("Id") if parts else None


# ---------------------------------------------------------------------------
# Pass 1: CLIP
# ---------------------------------------------------------------------------
def clip_pass(files: list[Path]) -> None:
    import torch

    # Read the finished Ids ONCE. Calling done() inside the list comprehension re-read every part file
    # for every video (4,500 x 142 reads) and stalled the start for over 10 minutes.
    finished = done("clip")
    todo = [f for f in files if f.stem not in finished]
    print(f"[clip] to do: {len(todo)}", flush=True)
    if not todo:
        return
    model, proc, dev = load_clip()
    start = time.time()
    for b in range(0, len(todo), VIDEOS_PER_BATCH):
        batch, images, owners = todo[b : b + VIDEOS_PER_BATCH], [], []
        # Decoding frames is the slow part (9 ffmpeg/ffprobe calls per video), and it runs in separate
        # ffmpeg processes, so 4 threads give real parallelism. pool.map keeps the videos in order.
        with ThreadPoolExecutor(max_workers=FRAME_WORKERS) as pool:
            results = list(pool.map(video_frames, batch))
        for f, frames in zip(batch, results, strict=True):
            if isinstance(frames, Exception):  # unreadable video: log it, skip it
                log_error(f.stem, "clip", frames)
            else:
                images += frames
                owners.append(f.stem)
        if not images:
            continue
        clip_all, clip_hook = clip_vectors(images, len(owners), model, proc, dev)
        d = clip_all.shape[1]
        df = pd.DataFrame(
            np.hstack([clip_all, clip_hook]).astype(np.float32),
            columns=[f"clip_all_{i}" for i in range(d)] + [f"clip_hook_{i}" for i in range(d)],
        )
        df.insert(0, "Id", owners)
        save("clip", df)
        n = min(b + VIDEOS_PER_BATCH, len(todo))
        if (b // VIDEOS_PER_BATCH) % 10 == 0 or n == len(todo):
            rate = n / (time.time() - start)
            print(
                f"  [clip] {n}/{len(todo)}  {rate:.1f} videos/s  ~{(len(todo) - n) / rate / 60:.0f} min left",
                flush=True,
            )
    del model
    gc.collect()
    if dev == "mps":
        torch.mps.empty_cache()


# ---------------------------------------------------------------------------
# Pass 2: Whisper transcripts
# ---------------------------------------------------------------------------
def whisper_pass(files: list[Path]) -> None:
    finished = done("whisper")
    todo = [f for f in files if f.stem not in finished]
    print(f"[whisper] to do: {len(todo)}", flush=True)
    rows, start = [], time.time()
    for i, f in enumerate(todo, 1):
        r = speech_or_empty(f)  # never raises: no audio or a Whisper error -> empty transcript
        if "error" in r:
            log_error(f.stem, "whisper", RuntimeError(r.pop("error")))
        rows.append({"Id": f.stem, **r})
        if len(rows) >= 100 or i == len(todo):
            save("whisper", pd.DataFrame(rows))
            rows = []
            rate = i / (time.time() - start)
            print(
                f"  [whisper] {i}/{len(todo)}  {rate:.2f} videos/s  ~{(len(todo) - i) / rate / 60:.0f} min left",
                flush=True,
            )
    gc.collect()


# ---------------------------------------------------------------------------
# Pass 3: MiniLM on transcripts, then combine everything
# ---------------------------------------------------------------------------
def combine() -> None:
    from virallens.features.text import embed

    clip = load_pass("clip")
    tr = load_pass("whisper")
    tr.to_parquet(TRANSCRIPTS, index=False)
    vecs = embed(tr["transcript"].fillna("").tolist())  # zeros for empty transcripts
    asr = pd.DataFrame(vecs, columns=[f"asr_{i}" for i in range(vecs.shape[1])])
    asr.insert(0, "Id", tr["Id"].to_numpy())
    asr["has_speech"] = (tr["transcript"].fillna("").str.len() > 0).astype("int8").to_numpy()
    table = clip.merge(asr, on="Id", how="left")
    table.to_parquet(OUT, index=False)
    print(
        f"embeddings: {len(table):,} videos | clip dims {sum(c.startswith('clip_all_') for c in table)} x2 | "
        f"asr dims {sum(c.startswith('asr_') for c in table)} | with speech {table['has_speech'].mean():.1%}"
    )


def main(limit: int | None = None) -> None:
    PARTS.mkdir(parents=True, exist_ok=True)
    files = sorted(VIDEO_DIR.glob("*.mp4"))[: limit or None]
    clip_pass(files)
    whisper_pass(files)
    combine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    main(ap.parse_args().limit)
