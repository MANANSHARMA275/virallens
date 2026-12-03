"""Train / validation / test split of all labelled videos (70 / 15 / 15).

Run:
    uv run python -m virallens.models.splits

Writes data/splits.parquet: one row per train Id with split = "train" | "val" | "test".

Rules:
- Stratified by ECR decile, so every split has the same mix of weak and strong hooks.
- Seed 42 (mixed into a hash of each Id), so the split is the same every time.
- ONE file for everything: the 4,500-video subset doesn't get its own split; it looks up
  each video's split here. A video is never "train" for one model and "test" for another.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
TRAIN = ROOT / "data" / "parquet" / "train.parquet"
SPLITS = ROOT / "data" / "splits.parquet"
SEED = 42
TRAIN_SHARE, VAL_SHARE = 0.70, 0.15  # test gets the remaining 0.15


def id_hash(video_id: str, seed: int = SEED) -> float:
    """A fixed, random-looking number in [0, 1) for each Id (the same Id always gives the same number)."""
    digest = hashlib.sha256(f"{seed}:{video_id}".encode()).hexdigest()
    return int(digest[:12], 16) / 16**12


def make_splits(df: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    """Return Id + split, 70/15/15, stratified by ecr_decile.

    WHY a hash and not train_test_split(random_state=42):
    the download subset was picked with groupby(...).sample(random_state=42). Both use the same
    random sequence inside each decile, so the subset's videos all landed in "train" (4,466 of 4,500).
    A hash of the Id is independent of every other random step in the project, and is still
    reproducible: it never changes for a given Id and seed.
    """
    out = df[["Id", "ecr_decile"]].copy()
    out["u"] = out["Id"].map(lambda i: id_hash(i, seed))
    # Within each decile, the position of the Id's hash (0..1): lowest 70% -> train, next 15% -> val, rest -> test.
    # Doing it per decile keeps the decile mix identical across splits (stratification).
    pos = out.groupby("ecr_decile")["u"].rank(method="first", pct=True)
    out["split"] = np.select([pos <= TRAIN_SHARE, pos <= TRAIN_SHARE + VAL_SHARE], ["train", "val"], default="test")
    return out[["Id", "split"]].sort_values("Id").reset_index(drop=True)


def load_splits() -> pd.DataFrame:
    """Read the saved split (Id, split). Build it first with `python -m virallens.models.splits`."""
    return pd.read_parquet(SPLITS)


def main() -> None:
    df = pd.read_parquet(TRAIN, columns=["Id", "ecr_decile"])
    splits = make_splits(df)
    SPLITS.parent.mkdir(parents=True, exist_ok=True)
    splits.to_parquet(SPLITS, index=False)

    merged = splits.merge(df, on="Id")
    print(splits["split"].value_counts().reindex(["train", "val", "test"]).to_string())
    print("\nshare of each decile per split (%):")
    print((pd.crosstab(merged["split"], merged["ecr_decile"], normalize="index") * 100).round(1).to_string())
    videos = {p.stem for p in (ROOT / "data" / "videos").glob("*.mp4")}
    print("\nvideo subset per split:", merged[merged["Id"].isin(videos)]["split"].value_counts().to_dict())


if __name__ == "__main__":
    main()
