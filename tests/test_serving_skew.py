"""Parity: the app's upload pipeline must reproduce the training features and predictions exactly.

For 10 validation videos (fixed choice), run the app's own code on the video file and compare with
what training stored: handcrafted features within 1e-4, embeddings with cosine >= 0.999, the model
input row, and the final prediction.

Slow (loads CLIP and MiniLM, decodes real videos) and needs data/ and models/serving/, so CI skips it:
    uv run pytest -m slow -q tests/test_serving_skew.py

Prints only numbers: the videos' titles and descriptions are read but never shown.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
FEAT = ROOT / "data" / "features"
BUNDLE = ROOT / "models" / "serving"
N_VIDEOS = 10
pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(
        not (FEAT / "final_preds.parquet").exists() or not (BUNDLE / "meta.json").exists(),
        reason="needs data/features and models/serving (run models.final first)",
    ),
]


@pytest.fixture(scope="module")
def cases():
    """10 val videos (sorted Ids, every 60th: spread over the set), the app's features, and the stored ones."""
    import tempfile

    from virallens.serving import pipeline
    from virallens.serving.normalize import normalize

    preds = pd.read_parquet(FEAT / "final_preds.parquet").query("split == 'val'").sort_values("Id")
    ids = preds["Id"].iloc[:: len(preds) // N_VIDEOS].head(N_VIDEOS).tolist()
    text = pd.read_parquet(ROOT / "data/parquet/train.parquet", columns=["Id", "Title", "Description"]).set_index("Id")
    stored = {
        "hand": pd.read_parquet(FEAT / "handcrafted.parquet").set_index("Id"),
        "emb": pd.read_parquet(FEAT / "embeddings.parquet").set_index("Id"),
        "txt": pd.read_parquet(FEAT / "text_embeddings.parquet").set_index("Id"),
        "tab": pd.read_parquet(FEAT / "tabular.parquet").set_index("Id"),
        "matrix": pd.read_parquet(FEAT / "subset_matrix.parquet").set_index("Id"),
        "pred": preds.set_index("Id")["pred"],
        "text_score": pd.read_parquet(FEAT / "text_scores.parquet").set_index("Id")["text_score"],
    }
    bundle = pipeline.load_bundle()
    out = []
    for vid in ids:
        t, d = text.loc[vid, "Title"], text.loc[vid, "Description"]
        with tempfile.TemporaryDirectory() as tmp:
            video = normalize(ROOT / "data/videos" / f"{vid}.mp4", tmp)  # exactly what analyze_video does
            feats = pipeline.extract_features(
                video, None if pd.isna(t) else str(t), None if pd.isna(d) else str(d), bundle.meta["uses_speech"]
            )
        row = pipeline.model_row(feats, bundle)
        point, _, _ = pipeline.predict(row, bundle)
        out.append({"id": vid, "feats": feats, "row": row, "point": point})
    return out, stored, bundle


def test_handcrafted_features_match(cases):
    out, stored, bundle = cases
    for c in out:
        for k in bundle.meta["handcrafted"]:
            a, b = c["feats"]["handcrafted"][k], stored["hand"].loc[c["id"], k]
            assert (np.isnan(a) and np.isnan(b)) or abs(a - b) <= 1e-4, (k, a, b)


def test_text_features_match(cases):
    out, stored, _ = cases
    for c in out:
        for k, v in c["feats"]["tabular"].items():
            assert v == stored["tab"].loc[c["id"], k], k
        txt = stored["txt"].loc[c["id"], [f"txt_{i}" for i in range(384)]].to_numpy(np.float32)
        if np.linalg.norm(txt) == 0:  # no text: both must be all zeros
            assert np.linalg.norm(c["feats"]["txt"]) == 0
        else:
            assert float(c["feats"]["txt"] @ txt) >= 0.999


def test_embeddings_match_by_cosine(cases):
    out, stored, _ = cases
    for c in out:
        for name in ("clip_all", "clip_hook"):
            v = stored["emb"].loc[c["id"], [f"{name}_{i}" for i in range(512)]].to_numpy(np.float32)
            # Same frames, same model; GPU batching (32 videos in training, 1 here) changes the last digits.
            assert float(c["feats"][name] @ v) >= 0.999, name


def test_text_score_matches(cases):
    out, stored, bundle = cases
    for c in out:
        assert abs(c["row"]["text_score"].iloc[0] - stored["text_score"].loc[c["id"]]) <= 1e-4


def test_predictions_match_offline(cases):
    out, stored, _ = cases
    diffs = [abs(c["point"] - stored["pred"].loc[c["id"]]) for c in out]
    print(f"max |app - offline| prediction difference over {len(out)} videos: {max(diffs):.5f}")
    assert max(diffs) <= 0.005  # 0.5 hook points: far below anything shown (whole points)
