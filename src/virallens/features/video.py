"""Hand-made video features for one file: shape, cuts, motion and brightness.

    from virallens.features.video import video_features
    video_features("data/videos/<Id>.mp4")  -> dict of numbers

The "hook" is the first seconds, so most features are measured twice:
over the whole video and over the first 3 seconds only.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

HOOK_SECONDS = 3.0
SAMPLE_FPS = 5  # 5 frames per second is enough to see motion and brightness changes
FRAME_WIDTH = 128  # tiny frames: fast and light on memory; motion and brightness survive downscaling


def probe(path: str | Path) -> dict:
    """Duration, fps, displayed width/height (rotation applied) via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,avg_frame_rate:stream_side_data=rotation:format=duration",
        "-of",
        "json",
        str(path),
    ]
    info = json.loads(subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True).stdout)
    s = info["streams"][0]
    w, h = s["width"], s["height"]
    rot = next((int(d["rotation"]) for d in s.get("side_data_list", []) if "rotation" in d), 0)
    if abs(rot) % 180 == 90:
        w, h = h, w
    num, den = s.get("avg_frame_rate", "0/1").split("/")
    return {
        "duration_s": float(info["format"]["duration"]),
        "fps": float(num) / float(den) if float(den) else np.nan,
        "width": w,
        "height": h,
    }


def grey_frames(path: str | Path, meta: dict | None = None) -> np.ndarray:
    """Decode the video as small greyscale frames at SAMPLE_FPS. Shape: (frames, height, width), values 0-255.

    ffmpeg does the decoding and resizing and pipes raw bytes to us, so we never hold full-size frames.
    """
    # We choose the exact output size (an even height that keeps the aspect ratio) and tell ffmpeg,
    # so we know precisely how many bytes make one frame. Guessing ffmpeg's own rounding could garble frames.
    meta = meta or probe(path)
    height = max(2, int(round(FRAME_WIDTH * meta["height"] / meta["width"] / 2)) * 2)
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-vf",
        f"fps={SAMPLE_FPS},scale={FRAME_WIDTH}:{height}",
        "-pix_fmt",
        "gray",
        "-f",
        "rawvideo",
        "-",
    ]
    raw = subprocess.run(cmd, capture_output=True, timeout=180, check=True).stdout
    frame_bytes = FRAME_WIDTH * height
    n = len(raw) // frame_bytes
    return np.frombuffer(raw[: n * frame_bytes], dtype=np.uint8).reshape(n, height, FRAME_WIDTH)


def motion(frames: np.ndarray) -> float:
    """Average change between consecutive frames (0 = still image, higher = more movement), scaled 0-1."""
    if len(frames) < 2:
        return 0.0
    diffs = np.abs(np.diff(frames.astype(np.int16), axis=0))
    return float(diffs.mean() / 255)


def scene_cuts(path: str | Path) -> list[float]:
    """Times (seconds) where PySceneDetect's ContentDetector sees a hard cut."""
    from scenedetect import ContentDetector, detect

    scenes = detect(str(path), ContentDetector(), show_progress=False)
    # Each scene is (start, end); every scene start after the first is a cut.
    return [start.seconds for start, _ in scenes[1:]]


def video_features(path: str | Path) -> dict:
    meta = probe(path)
    frames = grey_frames(path, meta)
    hook = frames[: int(HOOK_SECONDS * SAMPLE_FPS)]
    cuts = scene_cuts(path)
    duration = meta["duration_s"]
    return {
        **meta,
        "is_vertical": int(meta["height"] > meta["width"]),
        "cuts": len(cuts),
        "cuts_per_min": len(cuts) / duration * 60 if duration > 0 else np.nan,
        "cuts_first3s": sum(t < HOOK_SECONDS for t in cuts),
        "seconds_to_first_cut": cuts[0] if cuts else duration,
        "motion": motion(frames),
        "motion_first3s": motion(hook),
        "brightness_first3s": float(hook.mean() / 255) if len(hook) else np.nan,
        "brightness": float(frames.mean() / 255) if len(frames) else np.nan,
        "contrast_first3s": float(hook.std() / 255) if len(hook) else np.nan,
    }
