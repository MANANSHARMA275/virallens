"""ViralLens: predict the hook score of short videos."""

# On macOS, FAISS and LightGBM each ship their own copy of the OpenMP library (used for running loops
# on several CPU cores). If LightGBM's copy loads first, FAISS crashes with a segmentation fault in
# its first multi-core search. Loading FAISS first makes the two work together. Python always runs
# this file before any virallens module, so this one import fixes the order everywhere.
try:
    import faiss  # noqa: F401
except ImportError:  # FAISS is optional for code that doesn't search vectors
    pass
