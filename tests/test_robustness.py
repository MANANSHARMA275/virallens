"""Robustness: the same video exported by a phone must get (almost) the same score.

A creator won't upload the dataset's 480 px file; they upload what their phone exports: 1080x1920,
H.264 High profile at a high bitrate, 48 kHz audio. The app brings that back to the training format
(serving/normalize.py), but scaling up and down and two extra encodes still change pixels and sound
a little. This test takes 20 val videos, makes a phone-style export of each, runs the app on it, and
compares with the offline prediction for the original file:
  - Spearman between the two sets of 20 scores >= 0.9 (the ranking is kept)
  - mean absolute difference <= 0.05 (5 hook points)

Slow (20 full analyses) and needs data/ and models/serving/, so CI skips it:
    uv run pytest -m slow -q -s tests/test_robustness.py
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
FEAT = ROOT / "data" / "features"
N_VIDEOS = 20
OUT = ROOT / "results" / "robustness.json"
pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(
        not (FEAT / "final_preds.parquet").exists() or not (ROOT / "models/serving/meta.json").exists(),
        reason="needs data/features and models/serving (run models.final first)",
    ),
]


def phone_export(src: Path, dst: Path) -> Path:
    """What a phone's 'save video' produces: 1080 px wide, H.264 High, high bitrate, 48 kHz AAC."""
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-i", str(src),
        "-vf", "scale=1080:-2:flags=lanczos",
        "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-crf", "18",
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k", str(dst),
    ]  # fmt: skip
    subprocess.run(
        cmd, check=True, capture_output=True, timeout=900
    )  # 1080p encodes are slow on 8 GB with models loaded
    return dst


def test_phone_export_keeps_the_score(tmp_path):
    from virallens.serving import pipeline

    preds = pd.read_parquet(FEAT / "final_preds.parquet").query("split == 'val'").sort_values("Id")
    # Every 34th val video: spread over the set, and a different pick from the parity test's.
    chosen = preds.iloc[17 :: len(preds) // N_VIDEOS].head(N_VIDEOS)
    # Raw title/description, as a user would type them (see test_serving_skew.py); read-only.
    raw = pd.read_csv(ROOT / "data/raw/train_data.csv", usecols=["Id", "Title", "Description"], dtype=str)
    text = raw.set_index("Id").loc[chosen["Id"]]
    del raw
    pipeline.load_bundle()  # load models once, before timing anything

    phone = []
    for vid in chosen["Id"]:
        t, d = text.loc[vid, "Title"], text.loc[vid, "Description"]
        exported = phone_export(ROOT / "data/videos" / f"{vid}.mp4", tmp_path / f"{vid}.phone.mp4")
        result = pipeline.analyze_video(exported, None if pd.isna(t) else str(t), None if pd.isna(d) else str(d))
        phone.append(result["_point"])
        exported.unlink()

    offline = chosen["pred"].to_numpy()
    phone = np.array(phone)
    rho = float(spearmanr(offline, phone).statistic)
    mad = float(np.mean(np.abs(offline - phone)))
    worst = float(np.max(np.abs(offline - phone)))
    OUT.write_text(json.dumps({"n": N_VIDEOS, "spearman": rho, "mean_abs_diff": mad, "max_abs_diff": worst}, indent=2))
    print(f"phone export vs original: Spearman {rho:.3f}, mean |diff| {mad:.4f}, max |diff| {worst:.4f}")
    assert rho >= 0.9
    assert mad <= 0.05
