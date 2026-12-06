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
import sys
import tempfile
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
    # It needs 20 original videos, more than the parity kit keeps, so without data/videos it can't run.
    pytest.mark.skipif(
        not (ROOT / "data" / "videos").is_dir(),
        reason="data/videos is missing (deleted to free disk space): re-download with virallens.data.download",
    ),
]


def phone_export(src: Path, dst: Path) -> Path | None:
    """What a phone's 'save video' produces: 1080 px wide, H.264 High at 8 Mbit/s, 48 kHz AAC.

    On a Mac the hardware encoders (VideoToolbox / AudioToolbox) are used: that is what an iPhone export
    uses, and ffmpeg 9.1's built-in AAC encoder HANGS on some of these files at 48 kHz / 192k (seen
    5 Dec: 100% CPU forever, output stuck at 48 bytes). The output is capped at the source duration (-t)
    and each export gets 60 s; a file that times out is skipped (returns None)."""
    probe = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)]
    seconds = subprocess.run(probe, capture_output=True, text=True, check=True).stdout.strip()
    mac = sys.platform == "darwin"
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-t", seconds,
        "-vf", "scale=1080:-2:flags=lanczos",
        "-c:v", "h264_videotoolbox" if mac else "libx264", "-profile:v", "high", "-b:v", "8M",
        "-c:a", "aac_at" if mac else "aac", "-ar", "48000", "-b:a", "192k", str(dst),
    ]  # fmt: skip
    try:
        subprocess.run(cmd, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    except subprocess.TimeoutExpired:
        dst.unlink(missing_ok=True)
        return None
    return dst


def test_phone_export_keeps_the_score(tmp_path):
    from virallens.serving import pipeline
    from virallens.serving.normalize import normalize

    preds = pd.read_parquet(FEAT / "final_preds.parquet").query("split == 'val'").sort_values("Id")
    # Every 34th val video: spread over the set, and a different pick from the parity test's.
    chosen = preds.iloc[17 :: len(preds) // N_VIDEOS].head(N_VIDEOS)
    # Raw title/description, as a user would type them (see test_serving_skew.py); read-only.
    raw = pd.read_csv(ROOT / "data/raw/train_data.csv", usecols=["Id", "Title", "Description"], dtype=str)
    text = raw.set_index("Id").loc[chosen["Id"]]
    del raw

    # 1. Make every export first (fast, no models loaded yet), skipping any that time out.
    exports = {
        vid: phone_export(ROOT / "data/videos" / f"{vid}.mp4", tmp_path / f"{vid}.phone.mp4") for vid in chosen["Id"]
    }
    ok = [vid for vid, p in exports.items() if p is not None]
    print(f"phone exports made: {len(ok)} / {N_VIDEOS} (skipped after 60 s: {N_VIDEOS - len(ok)})")
    assert len(ok) >= 15, "too few exports to measure robustness"

    # 2. Analyse each export with the app's own pipeline; keep the hand-made features to see what moved.
    bundle = pipeline.load_bundle()
    phone, moved = [], []
    stored = pd.read_parquet(FEAT / "handcrafted.parquet").set_index("Id")
    for vid in ok:
        t, d = text.loc[vid, "Title"], text.loc[vid, "Description"]
        with tempfile.TemporaryDirectory() as tmp:  # the same steps as pipeline.analyze_video
            video = normalize(exports[vid], tmp)
            feats = pipeline.extract_features(video, None if pd.isna(t) else str(t), None if pd.isna(d) else str(d))
        point, _, _ = pipeline.predict(pipeline.model_row(feats, bundle), bundle)
        phone.append(point)
        hand = feats["handcrafted"]
        moved.append({k: abs(hand[k] - stored.loc[vid, k]) / (stored[k].std() or 1) for k in hand if k in stored})
        exports[vid].unlink()

    offline = chosen.set_index("Id").loc[ok, "pred"].to_numpy()
    phone = np.array(phone)
    rho = float(spearmanr(offline, phone).statistic)
    mad = float(np.mean(np.abs(offline - phone)))
    worst = float(np.max(np.abs(offline - phone)))
    # Which hand-made feature moved most (mean change, in standard deviations of that feature)
    shift = pd.DataFrame(moved).mean().sort_values(ascending=False).head(3).round(3).to_dict()
    OUT.write_text(json.dumps({"n": len(ok), "skipped": N_VIDEOS - len(ok), "spearman": rho, "mean_abs_diff": mad,
                               "max_abs_diff": worst, "most_moved_features_sd": shift}, indent=2))  # fmt: skip
    print(f"phone export vs original: Spearman {rho:.3f}, mean |diff| {mad:.4f}, max |diff| {worst:.4f}")
    print(f"hand-made features that moved most (in SDs): {shift}")
    assert rho >= 0.9
    assert mad <= 0.05
