"""PCA for the embeddings: squeeze each long embedding into a few numbers before LightGBM.

Shared by training (models/ablation.py, models/final.py) and serving (serving/pipeline.py), so a new
video is reduced with exactly the PCA that training fitted. Kept in its own small module so the app
doesn't import any training-only libraries (like MLflow) just to reach these two functions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

# name -> (column prefix of the raw embedding, number of PCA components to keep)
# (The text side reaches the video models as ONE number, the text model's score, so no text PCA.)
PCA_SPECS = {"clip": ("clip_all_", 32), "speech": ("asr_", 32)}


def fit_pcas(df: pd.DataFrame) -> dict[str, PCA]:
    """One PCA per embedding, fit on the TRAIN rows only (fitting on val/test would leak)."""
    train = df["split"].to_numpy() == "train"
    pcas = {}
    for name, (prefix, n) in PCA_SPECS.items():
        cols = [c for c in df.columns if c.startswith(prefix)]
        pcas[name] = PCA(n_components=n, random_state=42).fit(df.loc[train, cols].to_numpy(np.float32))
    return pcas


def apply_pcas(df: pd.DataFrame, pcas: dict[str, PCA], names: list[str] | None = None) -> list[pd.DataFrame]:
    """The fitted PCAs applied to any rows: training rows, or a single uploaded video in the app.
    names: only these blocks (the app has no speech columns); default all."""
    blocks = []
    for name, (prefix, n) in PCA_SPECS.items():
        if names is not None and name not in names:
            continue
        cols = [c for c in df.columns if c.startswith(prefix)]
        z = pcas[name].transform(df[cols].to_numpy(np.float32))
        blocks.append(pd.DataFrame(z, columns=[f"{name}_pc{i}" for i in range(n)], index=df.index))
    return blocks
