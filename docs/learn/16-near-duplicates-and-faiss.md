# 16. Near-duplicates and similar-video search (FAISS)

## Why look for near-duplicates?

On short-video apps the same clip is often re-posted: a new caption, a crop, a different upload. If one copy
lands in **train** and another in **test**, the model can "recognise" the test video instead of predicting
it, and the test score looks better than it really is. This is a hidden **leak**: no Id is shared, so the
usual checks don't catch it.

## How we checked (`models/dedup.py`)

1. Every video has a CLIP vector of length 1. For such vectors the **inner product is the cosine
   similarity**, so "find all pairs above 0.97" is a range search on inner products.
2. **FAISS** `IndexFlatIP` compares every vector with every other one *exactly* (4,500 × 4,500 ≈ 20 million
   comparisons: well under a second). `range_search` returns every neighbour above the threshold.
3. Pairs are linked into **groups** with a tiny union-find: if A≈B and B≈C, then A, B, C are one group.
4. A group whose members sit in different splits is **mixed**. `--fix` moves every member to the split of
   the member with the smallest Id hash (deterministic), so a group is never split.

## Exact vs approximate search

| | Exact (`IndexFlatIP`) | Approximate (e.g. IVF, HNSW) |
| --- | --- | --- |
| How | compares the query with every vector | first narrows to a few likely regions, then compares |
| Result | always the true nearest neighbours | usually the true ones, sometimes misses one |
| When | thousands to a few million vectors | tens of millions and more, or very fast lookups |

With 4,500 videos a search takes under a millisecond exactly, so there is no reason to accept misses.

## Similar videos in the app

The app's bundle has its own FAISS index of the 4,500 CLIP vectors, plus a small table of **stats only**
for each: hook decile, length, cuts in the first 3 seconds, has sound. No Id, title, frame or link is stored
next to it, so the app *cannot* show someone else's video even by mistake.

## Questions you should be able to answer

1. How can near-duplicates inflate a test score even when no Id appears twice?
2. Why is the inner product equal to the cosine similarity here?
3. When would you switch from an exact to an approximate FAISS index?
