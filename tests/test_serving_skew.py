"""Parity: the app's upload pipeline must reproduce the training features and predictions exactly.

For 10 validation videos (fixed choice), run the app's own code on the video file and compare with
what training stored: handcrafted features within 1e-4, embeddings with cosine >= 0.999, the model
input row, and the final prediction.

Slow (loads CLIP and MiniLM, decodes real videos) and needs data/ and models/serving/, so CI skips it:
    uv run pytest -m slow -q tests/test_serving_skew.py
On a server, run it on the small parity kit instead of data/ (python -m virallens.parity_kit):
    PARITY_DATA=/path/to/parity-kit pytest -m slow -q tests/test_serving_skew.py

Prints only numbers: the videos' titles and descriptions are read but never shown.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("PARITY_DATA") or ROOT / "data")  # the full data/ folder or a parity kit
FEAT = DATA / "features"
BUNDLE = Path(os.environ.get("VIRALLENS_MODEL_DIR") or ROOT / "models" / "serving")  # same setting as the app
N_VIDEOS = 10
pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(
        not (FEAT / "final_preds.parquet").exists() or not (BUNDLE / "meta.json").exists(),
        reason="needs data/features (or PARITY_DATA) and models/serving (run models.final first)",
    ),
    # The video files may be deleted to free disk space (6 GB); the 10 the test needs are kept in parity-kit/.
    pytest.mark.skipif(
        not (DATA / "videos").is_dir(),
        reason=f"{DATA / 'videos'} is missing: run with PARITY_DATA=parity-kit (python -m virallens.parity_kit)",
    ),
]


@pytest.fixture(scope="module")
def cases():
    """10 val videos (sorted Ids, every 60th: spread over the set), the app's features, and the stored ones."""
    import tempfile

    from virallens.parity_kit import parity_ids
    from virallens.serving import pipeline
    from virallens.serving.normalize import normalize

    preds = pd.read_parquet(FEAT / "final_preds.parquet").query("split == 'val'")
    ids = parity_ids(preds, N_VIDEOS)
    # RAW title/description (as a user would type them; read-only). Not train.parquet: its text is already
    # stripped, and hashtags are counted BEFORE stripping, so cleaned text loses edge hashtags.
    raw = pd.read_csv(DATA / "raw/train_data.csv", usecols=["Id", "Title", "Description"], dtype=str)
    text = raw.set_index("Id").loc[ids]
    del raw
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
            video = normalize(DATA / "videos" / f"{vid}.mp4", tmp)  # exactly what analyze_video does
            feats = pipeline.extract_features(video, None if pd.isna(t) else str(t), None if pd.isna(d) else str(d))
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
    print(f"mean |app - offline| difference: {np.mean(diffs):.5f}")
    # Not exactly 0: CLIP ran on the GPU in batches of 32 videos in training and 1 video in the app, which
    # changes the last digits (cosine >= 0.999, tested above). A tree split sitting right at such a value
    # can flip, moving one prediction by ~2 points (seen: 1 of 10 videos at 0.022, the rest <= 0.003).
    # Whisper used to be a much bigger source (random fallback); the served model no longer uses speech.
    assert np.mean(diffs) <= 0.005
    assert max(diffs) <= 0.03  # 3 hook points, well inside the "too close to call" threshold (12 points)
