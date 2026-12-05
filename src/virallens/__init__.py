"""ViralLens: predict the hook score of short videos."""

# Note for macOS: FAISS and LightGBM each ship their own copy of the OpenMP library (used to run loops
# on several CPU cores). In one process, whichever loads second crashes with a segmentation fault
# (FAISS searches after LightGBM; LightGBM training after FAISS). No import order fixes both, so the
# project never uses the two in the same process: FAISS only in the offline index/near-duplicate
# scripts, and the app searches look-alikes with plain NumPy (the same exact maths as IndexFlatIP).
# On Linux (Docker) both share one OpenMP, but one rule everywhere is simpler. See docs/learn.
