"""Find near-duplicate videos (reposts) that sit in different splits: a hidden leak.

Run (after the CLIP embeddings and data/splits.parquet exist):
    uv run python -m virallens.models.dedup

If the same video (or a re-upload with a new caption) is in train AND test, a model can "recognise"
it instead of predicting, and the test score looks better than it really is. The same goes for val
and test: we choose the model on val, so a copy of a val video in test leaks a little of that choice.

Method:
1. Cosine similarity between every pair of CLIP video vectors (FAISS range search, exact).
2. Pairs above 0.97 are "near-duplicates". (Checked by eye on 5 Dec 2026: the pair above 0.97 that
   crosses splits is a near-copy; pairs between 0.95 and 0.97 are different videos by the same
   creator, not reposts.)
3. Count pairs per split pair (train-train, train-val, train-test, val-test, ...).
4. STOP rule: if the cross-split pairs touching val (or test) are more than 1% of the val (or test)
   videos, stop and report: dropping that many would change the evaluation sets too much to do
   without a human decision. Nothing is written except the report.
5. Otherwise drop, from evaluation only, the val/test member of each cross-split pair (for a val-test
   pair, the test member: test must not contain a copy of the set we choose models on). The list goes
   to data/near_dup_drops.csv, which load_splits() applies for every model.
Writes results/near_duplicates.md (counts and Ids only).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from virallens.models.splits import NEAR_DUP_DROPS, load_splits
from virallens.serving.similar import load_vectors

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "results" / "near_duplicates.md"
THRESHOLD = 0.97
STOP_SHARE = 0.01  # cross-split pairs above 1% of val or test -> stop for a human decision
ORDER = ["train", "val", "test"]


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


def label_pairs(pairs: pd.DataFrame, splits: pd.Series) -> pd.DataFrame:
    """Add each member's split and the pair kind, e.g. "train-val" (always in train, val, test order)."""
    out = pairs.assign(split_a=pairs["a"].map(splits), split_b=pairs["b"].map(splits))
    out["kind"] = [
        "-".join(sorted((x, y), key=ORDER.index)) for x, y in zip(out["split_a"], out["split_b"], strict=True)
    ]
    return out


def stop_check(pairs: pd.DataFrame, n_videos: dict[str, int], share: float = STOP_SHARE) -> dict[str, dict]:
    """For val and test: cross-split pairs touching that split, the limit, and whether it is exceeded."""
    cross = pairs[pairs["split_a"] != pairs["split_b"]]
    out = {}
    for sp in ("val", "test"):
        n = int(((cross["split_a"] == sp) | (cross["split_b"] == sp)).sum())
        limit = share * n_videos[sp]
        out[sp] = {"pairs": n, "limit": limit, "stop": n > limit}
    return out


def eval_drops(pairs: pd.DataFrame) -> pd.DataFrame:
    """The video to leave out of evaluation for each cross-split pair.

    train-val / train-test: the val or test member (train keeps its video: dropping training data
    would not remove the leak's effect on the score, dropping the evaluation copy does).
    val-test: the test member, so test holds nothing that is a copy of the set models are chosen on.
    """
    rows = []
    for r in pairs[pairs["split_a"] != pairs["split_b"]].itertuples():
        # The later split in train -> val -> test order is the one to drop from.
        a_later = ORDER.index(r.split_a) > ORDER.index(r.split_b)
        rows.append(
            {
                "Id": r.a if a_later else r.b,
                "split": r.split_a if a_later else r.split_b,
                "kind": r.kind,
                "cosine": round(r.cosine, 4),
            }
        )
    return pd.DataFrame(rows, columns=["Id", "split", "kind", "cosine"]).drop_duplicates("Id")


def main() -> int:
    ids, vecs = load_vectors("clip_all_")
    splits = load_splits(drop_near_duplicates=False).set_index("Id")["split"]
    n_videos = pd.Series(ids).map(splits).value_counts().to_dict()
    pairs = label_pairs(near_duplicate_pairs(ids, vecs), splits)
    g = groups(pairs) if len(pairs) else {}
    kinds = pairs["kind"].value_counts()
    check = stop_check(pairs, n_videos)
    stop = any(c["stop"] for c in check.values())
    drops = eval_drops(pairs)

    lines = [
        f"# Near-duplicate check (CLIP cosine > {THRESHOLD})\n",
        f"- Videos compared: {len(ids):,} (train {n_videos['train']:,}, val {n_videos['val']:,}, "
        f"test {n_videos['test']:,})",
        f"- Near-duplicate pairs: {len(pairs):,} (in {len(set(g.values())) if g else 0} groups)",
        "",
        "| Pair kind | Pairs |",
        "| --- | --- |",
        *[
            f"| {k} | {int(kinds.get(k, 0))} |"
            for k in ("train-train", "train-val", "train-test", "val-val", "val-test", "test-test")
        ],
        "",
        "STOP rule (cross-split pairs touching a split must be at most 1% of its videos):",
        "",
        *[
            f"- {sp}: {c['pairs']} pair(s), limit {c['limit']:.1f} -> {'STOP' if c['stop'] else 'ok'}"
            for sp, c in check.items()
        ],
        "",
    ]
    if stop:
        lines.append("**STOPPED: too many cross-split pairs. Nothing was dropped; needs a human decision.**")
    else:
        lines += [
            f"Left out of evaluation everywhere (via load_splits): {len(drops)} video(s).",
            "",
            "| Id | split | pair kind | cosine |",
            "| --- | --- | --- | --- |",
            *[f"| {r.Id} | {r.split} | {r.kind} | {r.cosine:.4f} |" for r in drops.itertuples()],
        ]
        drops.to_csv(NEAR_DUP_DROPS, index=False)
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 2 if stop else 0


if __name__ == "__main__":
    sys.exit(main())
