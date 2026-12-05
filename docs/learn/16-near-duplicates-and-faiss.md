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
4. Each pair gets a **kind** from its two splits: train-train, train-val, train-test, val-test, ...
   Only pairs across different splits are a leak; train-train pairs are harmless.
5. **STOP rule**: if the cross-split pairs touching val (or test) are more than 1% of the val (or test)
   videos, the script stops and changes nothing. Dropping that many would change the evaluation sets
   enough to need a human decision.
6. Otherwise, the **val/test member of each cross-split pair is left out of evaluation** (for a val-test
   pair, the test member: we choose models on val, so test must not contain a copy of a val video). The
   list goes to `data/near_dup_drops.csv`, and `load_splits()` removes those Ids for *every* model. One
   place, so the filtered sets are the same everywhere. If the file is missing, `load_splits()` raises an
   error instead of quietly using unfiltered sets.

## What we found (5 Dec 2026)

7 pairs above 0.97 among 4,500 videos: 6 train-train, 0 train-val, 0 train-test, 1 val-test (well under
the STOP limit of about 7 for each). One test video was left out, so the video test set is 680.

We also looked at the frames of the pairs *just below* the threshold (0.95-0.97). They are not reposts:
they are **different videos by the same creator** in the same place (same trampoline, same skatepark,
same make-up artist). That is a softer leak the dataset can't fix: there is no creator Id, so we can't
keep each creator inside one split. It is listed as a limitation in the model card.

## Why drop from evaluation, not from training?

The leak is "the model has seen this video before". Dropping the *training* copy would need retraining
and throws away labelled data; dropping the *evaluation* copy removes the effect on the score directly.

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
4. Why does `load_splits()` raise an error when the drop file is missing, instead of carrying on?
