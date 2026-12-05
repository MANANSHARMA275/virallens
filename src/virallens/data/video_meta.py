"""Read technical metadata from every downloaded video with ffprobe.

Run:
    uv run python -m virallens.data.video_meta

Reads   data/videos/*.mp4
Writes  data/parquet/video_meta.parquet         one row per readable video
        data/parquet/video_meta_errors.csv      one row per file ffprobe could not read

ffprobe (part of ffmpeg) reads a file's header: it does not decode the whole video,
so it takes a fraction of a second per file.
"""

from __future__ import annotations

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
VIDEO_DIR = ROOT / "data" / "videos"
OUT = ROOT / "data" / "parquet" / "video_meta.parquet"
ERRORS = ROOT / "data" / "parquet" / "video_meta_errors.csv"

FFPROBE_CMD = [
    "ffprobe",
    "-v",
    "error",
    "-show_entries",
    "format=duration,size:stream=codec_type,width,height,avg_frame_rate,r_frame_rate"
    ":stream_tags=rotate:stream_side_data=rotation",
    "-of",
    "json",
]


def parse_rate(rate: str | None) -> float | None:
    """ffprobe gives frame rates as fractions like '30000/1001' (= 29.97)."""
    if not rate or "/" not in rate:
        return None
    num, den = rate.split("/")
    return float(num) / float(den) if float(den) else None


def rotation(stream: dict) -> int:
    """Phones often store the video sideways plus a 'rotate 90' flag. Find that flag."""
    for side in stream.get("side_data_list", []):
        if "rotation" in side:
            return int(side["rotation"])
    return int(stream.get("tags", {}).get("rotate", 0))


def probe(path: Path) -> dict:
    """Return one metadata row, or a row with an 'error' key. Never raises."""
    video_id = path.stem
    try:
        proc = subprocess.run(FFPROBE_CMD + [str(path)], capture_output=True, text=True, timeout=30)
        if proc.returncode != 0:
            return {"Id": video_id, "error": proc.stderr.strip()[:200] or f"exit code {proc.returncode}"}
        info = json.loads(proc.stdout)
        streams = info.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        if video is None:
            return {"Id": video_id, "error": "no video stream"}

        width, height = video.get("width"), video.get("height")
        if abs(rotation(video)) % 180 == 90:
            # Displayed sideways: what the viewer sees has width and height swapped.
            width, height = height, width
        # avg_frame_rate is the real average; r_frame_rate is a fallback when avg is '0/0'.
        fps = parse_rate(video.get("avg_frame_rate")) or parse_rate(video.get("r_frame_rate"))
        duration = info.get("format", {}).get("duration")
        return {
            "Id": video_id,
            "duration_s": float(duration) if duration else None,
            "width": width,
            "height": height,
            "fps": round(fps, 3) if fps else None,
            "has_audio": any(s.get("codec_type") == "audio" for s in streams),
            "file_size_bytes": path.stat().st_size,
        }
    except Exception as e:  # timeout, bad JSON, anything else: log it and move on
        return {"Id": video_id, "error": f"{type(e).__name__}: {str(e)[:150]}"}


def main() -> None:
    files = sorted(VIDEO_DIR.glob("*.mp4"))
    # ffprobe runs as a separate program, so threads can run 4 of them at once.
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(probe, files))

    ok = [r for r in rows if "error" not in r]
    bad = [r for r in rows if "error" in r]
    meta = pd.DataFrame(ok).astype(
        {"Id": "string", "width": "Int32", "height": "Int32", "has_audio": "bool", "file_size_bytes": "int64"}
    )
    meta = meta.sort_values("Id").reset_index(drop=True)  # stable order: same input -> same file
    OUT.parent.mkdir(parents=True, exist_ok=True)
    meta.to_parquet(OUT, index=False)
    pd.DataFrame(bad, columns=["Id", "error"]).to_csv(ERRORS, index=False)

    vertical = (meta["height"] > meta["width"]).sum()
    print(f"files: {len(files)}, readable: {len(meta)}, unreadable: {len(bad)} (see {ERRORS.name})")
    print(
        f"vertical (height > width): {vertical} ({vertical / max(len(meta), 1):.1%}), "
        f"horizontal: {(meta['width'] > meta['height']).sum()}, square: {(meta['width'] == meta['height']).sum()}"
    )
    d = meta["duration_s"]
    print(
        f"duration s: min {d.min():.1f}, median {d.median():.1f}, max {d.max():.1f}, "
        f"p5 {d.quantile(0.05):.1f}, p95 {d.quantile(0.95):.1f}"
    )
    print(
        f"with audio: {meta['has_audio'].mean():.1%}; fps median {meta['fps'].median():.1f}; "
        f"total GB {meta['file_size_bytes'].sum() / 1e9:.2f}"
    )


if __name__ == "__main__":
    main()
