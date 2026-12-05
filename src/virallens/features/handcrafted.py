"""Run the video and audio feature functions on every downloaded video, 4 at a time.

Run:
    uv run python -m virallens.features.handcrafted            # all videos (resumes if stopped)
    uv run python -m virallens.features.handcrafted --limit 20 # quick test

Writes
    data/features/handcrafted_parts/part_*.parquet   progress, 250 videos per part (lets a stopped run resume)
    data/features/handcrafted.parquet                all parts combined, one row per video
    data/features/handcrafted_errors.csv             one row per video that failed, with the error
"""

from __future__ import annotations

import argparse
import time
import traceback
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
VIDEO_DIR = ROOT / "data" / "videos"
FEATURES_DIR = ROOT / "data" / "features"
PARTS = FEATURES_DIR / "handcrafted_parts"
OUT = FEATURES_DIR / "handcrafted.parquet"
ERRORS = FEATURES_DIR / "handcrafted_errors.csv"
PART_SIZE = 250
WORKERS = 4  # 4 processes: each decodes one video; more would compete for memory and CPU


def one(path: str) -> dict:
    """Features for one video. Runs in a worker process. Never raises: errors come back as data."""
    # Imports inside the worker so each process loads its own libraries.
    from virallens.features.audio import audio_features
    from virallens.features.video import video_features

    video_id = Path(path).stem
    try:
        return {"Id": video_id, **video_features(path), **audio_features(path)}
    except Exception as e:
        return {
            "Id": video_id,
            "error": f"{type(e).__name__}: {str(e)[:200]}",
            "trace": traceback.format_exc(limit=2)[-300:],
        }


def done_ids() -> set[str]:
    ids = set()
    for p in PARTS.glob("part_*.parquet"):
        ids |= set(pd.read_parquet(p, columns=["Id"])["Id"])
    if ERRORS.exists():
        ids |= set(pd.read_csv(ERRORS, dtype={"Id": str})["Id"])
    return ids


def save_part(rows: list[dict]) -> None:
    ok = [r for r in rows if "error" not in r]
    bad = [r for r in rows if "error" in r]
    if ok:
        n = len(list(PARTS.glob("part_*.parquet")))
        pd.DataFrame(ok).to_parquet(PARTS / f"part_{n:04d}.parquet", index=False)
    if bad:
        pd.DataFrame(bad)[["Id", "error"]].to_csv(ERRORS, mode="a", header=not ERRORS.exists(), index=False)


def main(limit: int | None = None) -> None:
    PARTS.mkdir(parents=True, exist_ok=True)
    files = sorted(VIDEO_DIR.glob("*.mp4"))
    skip = done_ids()
    todo = [str(f) for f in files if f.stem not in skip]
    if limit:
        todo = todo[:limit]
    print(f"videos: {len(files)}, already done: {len(skip)}, to process: {len(todo)}", flush=True)

    start, buffer, n_done, n_err = time.time(), [], 0, 0
    # imap_unordered hands each worker a new video as soon as it is free; chunksize=4 cuts overhead.
    # maxtasksperchild restarts a worker now and then, so any slow memory growth is released.
    with Pool(WORKERS, maxtasksperchild=200) as pool:
        for row in pool.imap_unordered(one, todo, chunksize=4):
            buffer.append(row)
            n_done += 1
            n_err += "error" in row
            if len(buffer) >= PART_SIZE:
                save_part(buffer)
                buffer = []
                rate = n_done / (time.time() - start)
                print(
                    f"  {n_done}/{len(todo)} done, {n_err} errors, {rate:.1f} videos/s, "
                    f"~{(len(todo) - n_done) / rate / 60:.0f} min left",
                    flush=True,
                )
    if buffer:
        save_part(buffer)

    parts = [pd.read_parquet(p) for p in sorted(PARTS.glob("part_*.parquet"))]
    table = pd.concat(parts, ignore_index=True).drop_duplicates("Id").sort_values("Id")
    table.to_parquet(OUT, index=False)
    print(
        f"handcrafted features: {len(table):,} videos, {table.shape[1] - 1} features, "
        f"{n_err} errors this run, {time.time() - start:.0f} s -> {OUT.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    main(ap.parse_args().limit)
