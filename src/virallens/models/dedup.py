"""Find near-duplicate videos (reposts) that sit in different splits: a hidden leak.

Run (after the CLIP embeddings exist):
    uv run python -m virallens.models.dedup            # report only
    uv run python -m virallens.models.dedup --fix      # also move mixed groups into one split

If the same video (or a re-upload with a new caption) is in train AND test, a model can "recognise"
it instead of predicting, and the test score looks better than it really is.

Method:
1. Cosine similarity between every pair of CLIP video vectors (FAISS range search, exact).
2. Pairs above 0.97 are "near-duplicates". Linked pairs form groups (connected components):
   if A~B and B~C, then A, B and C are one group.
3. A group is "mixed" if its members sit in different splits.
4. --fix: give every member of a mixed group the split of the member with the smallest Id hash
   (a deterministic rule), and save data/splits.parquet. Writes results/near_duplicates.md either way.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from virallens.models.splits import SPLITS, id_hash, load_splits
from virallens.serving.similar import load_vectors

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "results" / "near_duplicates.md"
THRESHOLD = 0.97


def near_duplicate_pairs(ids: list[str], vecs: np.ndarray, threshold: float = THRESHOLD) -> pd.DataFrame:
    import faiss

    index = faiss.IndexFlatIP(vecs.shape[1])
    index.add(vecs)
    # range_search returns, for every vector, all vectors with inner product above the threshold.
    lims, scores, hits = index.range_search(vecs, threshold)
    rows = []
    for i in range(len(ids)):
        for s, j in zip(scores[lims[i] : lims[i + 1]], hits[lims[i] : lims[i + 1]], strict=True):
            if j > i:  # each pair once, and never a video with itself
                rows.append((ids[i], ids[j], float(s)))
    return pd.DataFrame(rows, columns=["a", "b", "cosine"])


def groups(pairs: pd.DataFrame) -> dict[str, int]:
    """Connected components with a tiny union-find: returns Id -> group number."""
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]  # path halving keeps the trees flat
            x = parent[x]
        return x

    for a, b in zip(pairs["a"], pairs["b"], strict=True):
        parent[find(a)] = find(b)
    roots = {x: find(x) for x in parent}
    numbering = {r: i for i, r in enumerate(sorted(set(roots.values())))}
    return {x: numbering[r] for x, r in roots.items()}


def main(fix: bool = False) -> None:
    ids, vecs = load_vectors("clip_all_")
    splits = load_splits().set_index("Id")["split"]
    pairs = near_duplicate_pairs(ids, vecs)
    pairs["split_a"] = pairs["a"].map(splits)
    pairs["split_b"] = pairs["b"].map(splits)
    cross = pairs[pairs["split_a"] != pairs["split_b"]]
    leak = cross[(cross["split_a"] == "train") | (cross["split_b"] == "train")]

    g = groups(pairs) if len(pairs) else {}
    gdf = pd.DataFrame({"Id": list(g), "group": list(g.values())})
    gdf["split"] = gdf["Id"].map(splits)
    mixed = gdf.groupby("group")["split"].nunique()
    mixed_groups = mixed[mixed > 1].index
    moved = 0
    if fix and len(mixed_groups):
        new = load_splits()
        for grp in mixed_groups:
            members = gdf[gdf["group"] == grp]["Id"].tolist()
            keeper = min(members, key=id_hash)  # deterministic: smallest hash decides the split
            target = splits[keeper]
            change = new["Id"].isin(members) & (new["split"] != target)
            moved += int(change.sum())
            new.loc[new["Id"].isin(members), "split"] = target
        new.to_parquet(SPLITS, index=False)

    lines = [
        "# Near-duplicate check (CLIP cosine > 0.97)\n",
        f"- Videos compared: {len(ids):,}",
        f"- Near-duplicate pairs: {len(pairs):,} (in {len(set(g.values())) if g else 0} groups, "
        f"{len(gdf):,} videos involved)",
        f"- Pairs across different splits: {len(cross):,}",
        f"- Pairs with one video in train and the other in val or test (the leak we care about): {len(leak):,}",
        f"- Groups spanning more than one split: {len(mixed_groups)}",
        f"- Videos moved to their group's split: {moved}" if fix else "- Report only (no splits changed).",
        "",
        "Cosine similarity of the most similar cross-split pairs (Ids only):",
        "",
        "| a | b | cosine | split a | split b |",
        "| --- | --- | --- | --- | --- |",
        *[
            f"| {r.a} | {r.b} | {r.cosine:.4f} | {r.split_a} | {r.split_b} |"
            for r in cross.sort_values("cosine", ascending=False).head(15).itertuples()
        ],
    ]
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", action="store_true")
    main(ap.parse_args().fix)
