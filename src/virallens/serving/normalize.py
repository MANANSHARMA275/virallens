"""Bring an uploaded video into the same format as the training videos, before any feature is computed.

Why: the training videos all came from the dataset mirror already re-encoded the same way:
H.264 (Main profile), at most 480 px wide, at most 60 fps, AAC audio at 44.1 kHz. Some features react
to the encoding, not just the content: scene-cut detection is more or less sensitive depending on
resolution, brightness/contrast/motion shift a little with compression, and loudness depends on the
audio encoding. A 4K 60 fps phone export would otherwise look different to the model from the same
video as it appears in the dataset. So uploads get the dataset's format.

A file that is ALREADY in the training format is used as it is (no re-encode). That is what lets the
parity test compare the app's features with the stored training features exactly.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

MAX_WIDTH = 480  # training videos: 480 px wide (vertical 480x852 almost always)
MAX_FPS = 60.5  # training videos: 10-60 fps (mostly 30); only faster files (e.g. 120 fps slow-motion) change
VIDEO_CODEC = "h264"
AUDIO_CODECS = {"aac"}


def describe(path: str | Path) -> dict:
    """Codec, displayed width and fps of the video stream, and the audio codec (None if no audio)."""
    cmd = ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]
    streams = json.loads(subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True).stdout)["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    w, h = v["width"], v["height"]
    rot = next((int(d["rotation"]) for d in v.get("side_data_list", []) if "rotation" in d), 0)
    if abs(rot) % 180 == 90:  # phones store portrait video as landscape + a rotation flag
        w, h = h, w
    num, den = v.get("avg_frame_rate", "0/1").split("/")
    return {
        "codec": v["codec_name"],
        "width": w,
        "fps": float(num) / float(den) if float(den) else 0.0,
        "rotated": rot != 0,
        "audio_codec": a["codec_name"] if a else None,
    }


def needs_normalizing(info: dict) -> bool:
    return (
        info["codec"] != VIDEO_CODEC
        or info["width"] > MAX_WIDTH
        or info["fps"] > MAX_FPS
        or info["rotated"]
        or (info["audio_codec"] is not None and info["audio_codec"] not in AUDIO_CODECS)
    )


def normalize(path: str | Path, out_dir: str | Path) -> Path:
    """Return a path to a training-format version of the video: the file itself, or a new re-encoded file
    in out_dir (the caller deletes it). ffmpeg applies the rotation flag while decoding, so the output
    is upright and has no flag."""
    path = Path(path)
    info = describe(path)
    if not needs_normalizing(info):
        return path
    out = Path(out_dir) / f"{path.stem}.normalized.mp4"
    filters = [f"scale='min({MAX_WIDTH},iw)':-2"]  # -2: keep the aspect ratio with an even height
    if info["fps"] > MAX_FPS:
        filters.append("fps=30")
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-i", str(path),
        "-map", "0:v:0", "-map", "0:a:0?",  # first video stream, first audio stream if there is one
        "-vf", ",".join(filters),
        "-c:v", "libx264", "-profile:v", "main", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "26",
        "-c:a", "aac", "-ar", "44100", "-b:a", "96k",
        "-movflags", "+faststart", str(out),
    ]  # fmt: skip
    subprocess.run(cmd, capture_output=True, timeout=300, check=True)
    return out
