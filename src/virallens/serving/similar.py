"""Find visually similar videos with a FAISS index over CLIP embeddings.

Two indexes:
- The APP look-alike data (models/serving/similar_vectors.npy + similar_stats.parquet), built by `app_index()` during
  the final training step: TRAIN-split videos only (after the near-duplicate filter), so the app never
  surfaces a test video, and a stats table with NO Id: hook score, decile, length, cuts, sound.
- A research index of all videos with their Ids (data/index/, local only), for checks like dedup:
    uv run python -m virallens.serving.similar --build
Use the research one:
    from virallens.serving.similar import similar
    similar("<video_id>", k=5)   -> list of (video_id, cosine similarity), most similar first

The CLIP vectors are normalised to length 1, so the inner product of two vectors IS their cosine
similarity (1 = identical direction, 0 = unrelated). IndexFlatIP compares against every vector exactly;
with ~4,500 videos that takes under a millisecond, so no approximate index is needed.
"""

from __future__ import annotations

import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
EMBEDDINGS = ROOT / "data" / "features" / "embeddings.parquet"
INDEX_DIR = ROOT / "data" / "index"
INDEX_FILE = INDEX_DIR / "clip_all.faiss"
IDS_FILE = INDEX_DIR / "clip_all_ids.parquet"


def load_vectors(prefix: str = "clip_all_") -> tuple[list[str], np.ndarray]:
    df = pd.read_parquet(EMBEDDINGS)
    cols = [c for c in df.columns if c.startswith(prefix)]
    vecs = np.ascontiguousarray(df[cols].to_numpy(np.float32))
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)  # make sure: length 1
    return df["Id"].tolist(), vecs


def build_index(ids: list[str], vecs: np.ndarray):
    import faiss

    index = faiss.IndexFlatIP(vecs.shape[1])  # exact search by inner product (= cosine here)
    index.add(vecs)
    return index


def app_index(out_dir: Path) -> int:
    """The app's look-alike data from train-split videos only. Returns the number of videos.

    Saved as plain unit-length vectors (similar_vectors.npy): the app searches them with NumPy, because
    FAISS and LightGBM can't share a process on macOS (see virallens/__init__.py). For 3,136 vectors an
    exact search is a single matrix product (~1 ms), the same result IndexFlatIP would give.
    """
    from virallens.models.splits import load_splits

    ids, vecs = load_vectors()
    train_ids = set(load_splits().query("split == 'train'")["Id"])  # near-duplicate drops applied
    keep = [i for i, v in enumerate(ids) if v in train_ids]
    hand = pd.read_parquet(ROOT / "data" / "features" / "handcrafted.parquet").set_index("Id")
    labels = pd.read_parquet(ROOT / "data" / "parquet" / "train.parquet", columns=["Id", "ECR", "ecr_decile"])
    labels = labels.set_index("Id")
    kept = [ids[i] for i in keep]
    stats = pd.DataFrame(
        {
            # ECR is spread evenly over 0..1 in this dataset, so ECR x 100 reads as a percentile.
            "hook_score": (labels.loc[kept, "ECR"] * 100).round().astype(int).to_numpy(),
            "hook_decile": (labels.loc[kept, "ecr_decile"].astype(int) + 1).to_numpy(),  # 1 weakest .. 10
            "duration_s": hand.loc[kept, "duration_s"].round(1).to_numpy(),
            "cuts_first3s": hand.loc[kept, "cuts_first3s"].astype(int).to_numpy(),
            "has_audio": hand.loc[kept, "has_audio"].astype(int).to_numpy(),
        }
    )  # deliberately no Id: the app must never point at other people's videos
    out_dir.mkdir(parents=True, exist_ok=True)
    np.save(out_dir / "similar_vectors.npy", np.ascontiguousarray(vecs[keep]))
    stats.to_parquet(out_dir / "similar_stats.parquet", index=False)
    (out_dir / "similar.faiss").unlink(missing_ok=True)  # older bundles had a FAISS file
    return len(keep)


def build() -> None:
    import faiss

    ids, vecs = load_vectors()
    index = build_index(ids, vecs)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_FILE))
    pd.DataFrame({"Id": ids}).to_parquet(IDS_FILE, index=False)
    print(f"index: {index.ntotal:,} videos x {vecs.shape[1]} dims -> {INDEX_FILE.relative_to(ROOT)}")


@lru_cache(maxsize=1)
def _loaded():
    """Load the index once per process, then reuse it."""
    import faiss

    index = faiss.read_index(str(INDEX_FILE))
    ids = pd.read_parquet(IDS_FILE)["Id"].tolist()
    return index, ids, {v: i for i, v in enumerate(ids)}


def similar(video_id: str, k: int = 5) -> list[tuple[str, float]]:
    """The k videos most similar to video_id (the video itself excluded)."""
    index, ids, pos = _loaded()
    if video_id not in pos:
        raise KeyError(f"{video_id} is not in the index")
    query = index.reconstruct(pos[video_id]).reshape(1, -1)
    scores, hits = index.search(query, k + 1)  # +1: the video always finds itself first
    return [(ids[h], float(s)) for h, s in zip(hits[0], scores[0], strict=True) if h != pos[video_id] and h >= 0][:k]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true", help="research index of all videos (local only)")
    ap.add_argument("--app", action="store_true", help="the app index: train videos, stats only")
    ap.add_argument("--query", default=None)
    a = ap.parse_args()
    if a.build:
        build()
    if a.app:
        out = ROOT / "models" / "serving"
        print(f"app look-alikes: {app_index(out):,} train videos -> {out.relative_to(ROOT)}/similar_vectors.npy")
    if a.query:
        for vid, s in similar(a.query):
            print(f"{vid}  {s:.3f}")
