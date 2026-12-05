"""No training-serving skew: the app's features for a known video must equal the training features.

Slow (loads CLIP and MiniLM, decodes a real video) and needs data/ and models/serving/, so CI skips it:
    uv run pytest -m slow -q

Prints only numbers: the video's title and description are read but never shown.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
FEAT = ROOT / "data" / "features"
needs_data = pytest.mark.skipif(not (FEAT / "subset_matrix.parquet").exists()
                                or not (ROOT / "models" / "serving" / "meta.json").exists(),
                                reason="needs data/features and models/serving (run the training first)")


@pytest.fixture(scope="module")
def known():
    """The first test-split video that has every feature, with its stored training features."""
    matrix = pd.read_parquet(FEAT / "subset_matrix.parquet")
    vid = sorted(matrix.loc[matrix["split"] == "test", "Id"])[0]
    text = pd.read_parquet(ROOT / "data" / "parquet" / "train.parquet", columns=["Id", "Title", "Description"])
    row = text[text["Id"] == vid].iloc[0]
    return {
        "id": vid,
        "path": ROOT / "data" / "videos" / f"{vid}.mp4",
        "title": None if pd.isna(row["Title"]) else str(row["Title"]),
        "description": None if pd.isna(row["Description"]) else str(row["Description"]),
        "matrix": matrix[matrix["Id"] == vid].iloc[0],
        "hand": pd.read_parquet(FEAT / "handcrafted.parquet").set_index("Id").loc[vid],
        "emb": pd.read_parquet(FEAT / "embeddings.parquet").set_index("Id").loc[vid],
        "txt": pd.read_parquet(FEAT / "text_embeddings.parquet").set_index("Id").loc[vid],
        "tab": pd.read_parquet(FEAT / "tabular.parquet").set_index("Id").loc[vid],
    }


@pytest.fixture(scope="module")
def served(known):
    from virallens.serving import pipeline

    bundle = pipeline.load_bundle()
    feats = pipeline.extract_features(known["path"], known["title"], known["description"],
                                      uses_speech=bundle.meta["uses_speech"])
    return feats, pipeline.model_row(feats, bundle), bundle


@pytest.mark.slow
@needs_data
def test_handcrafted_features_match(known, served):
    feats, _, bundle = served
    for k in bundle.meta["handcrafted"]:
        a, b = feats["handcrafted"][k], known["hand"][k]
        assert (np.isnan(a) and np.isnan(b)) or a == pytest.approx(b, rel=1e-6, abs=1e-9), k


@pytest.mark.slow
@needs_data
def test_text_features_match(known, served):
    feats, _, _ = served
    for k, v in feats["tabular"].items():
        assert v == known["tab"][k], k
    stored = known["txt"][[f"txt_{i}" for i in range(384)]].to_numpy(np.float32)
    assert np.allclose(feats["txt"], stored, atol=1e-4)


@pytest.mark.slow
@needs_data
def test_clip_vectors_match(known, served):
    feats, _, _ = served
    for name in ("clip_all", "clip_hook"):
        stored = known["emb"][[f"{name}_{i}" for i in range(512)]].to_numpy(np.float32)
        # Same frames, same model; the GPU may batch differently (32 videos in training, 1 here),
        # which changes the last digits, so compare by cosine similarity.
        assert float(feats[name] @ stored) > 0.999, name


@pytest.mark.slow
@needs_data
def test_model_input_row_matches_training_row(known, served):
    _, row, _ = served
    stored = known["matrix"][row.columns].astype(float).to_numpy()
    assert np.allclose(row.iloc[0].to_numpy(), stored, atol=2e-3, equal_nan=True)
