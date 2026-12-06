"""A small "parity kit": everything the parity test needs, for 10 validation videos, to run on a server.

    uv run --no-sync python -m virallens.parity_kit build parity-kit     # on the Mac -> ./parity-kit (~20 MB)

Why: the parity test (tests/test_serving_skew.py) checks that the app computes the same features and
predictions as training. On the Mac it reads the full data/ folder (gigabytes, never copied to a server).
A server can differ from the Mac (x86 vs ARM, another ffmpeg build), so the last deploy step runs the test
THERE, on just these 10 videos, and then deletes the server's copy (see deploy/README.md). The Mac keeps
its copy in parity-kit/ (git-ignored): data/videos may be deleted to free disk space, and this kit is then
the only way to run the check. Building needs data/videos.

The kit mirrors the data/ layout, filtered to the same 10 Ids the test picks:
    parity-kit/raw/train_data.csv          Id, Title, Description of the 10 videos (as a user would type them)
    parity-kit/features/*.parquet          the features and predictions training stored for them
    parity-kit/videos/<Id>.mp4             the 10 video files
Point the test at it with PARITY_DATA=/path/to/parity-kit. Not for git (other people's videos and text);
data/raw/ is only read, never changed.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
N_VIDEOS = 10
FEATURE_FILES = [
    "final_preds.parquet",
    "handcrafted.parquet",
    "embeddings.parquet",
    "text_embeddings.parquet",
    "tabular.parquet",
    "subset_matrix.parquet",
    "text_scores.parquet",
]


def parity_ids(preds: pd.DataFrame, n: int = N_VIDEOS) -> list[str]:
    """The test's fixed choice: val videos sorted by Id, every k-th one (spread over the set)."""
    val = preds.query("split == 'val'").sort_values("Id")
    return val["Id"].iloc[:: max(1, len(val) // n)].head(n).tolist()


def build(out: Path) -> None:
    if out.exists():
        raise SystemExit(f"{out} already exists: delete it first")
    preds = pd.read_parquet(DATA / "features" / "final_preds.parquet")
    ids = parity_ids(preds)
    (out / "features").mkdir(parents=True)
    (out / "videos").mkdir()
    (out / "raw").mkdir()
    for name in FEATURE_FILES:
        df = pd.read_parquet(DATA / "features" / name)
        df[df["Id"].astype(str).isin(ids)].to_parquet(out / "features" / name, index=False)
    # Only 3 columns of 10 rows from the raw CSV, read in chunks (8 GB Mac); the original is not touched.
    rows = []
    for chunk in pd.read_csv(
        DATA / "raw" / "train_data.csv", usecols=["Id", "Title", "Description"], dtype=str, chunksize=20_000
    ):
        rows.append(chunk[chunk["Id"].isin(ids)])
    pd.concat(rows).to_csv(out / "raw" / "train_data.csv", index=False)
    for vid in ids:
        shutil.copy2(DATA / "videos" / f"{vid}.mp4", out / "videos" / f"{vid}.mp4")
    # The kit must pick the same 10 videos as the full data does, or the comparison means nothing.
    assert parity_ids(pd.read_parquet(out / "features" / "final_preds.parquet")) == ids
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6
    print(f"parity kit -> {out} ({len(ids)} videos, {size:.0f} MB)")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "build":
        raise SystemExit("usage: python -m virallens.parity_kit build <folder>")
    build(Path(sys.argv[2]))
