"""Typical values of strong hooks (top 30% ECR in the TRAIN split), for specific, honest tips.

    uv run --no-sync python -m virallens.serving.benchmarks     # -> models/serving/hook_benchmarks.json

A tip like "Your first cut comes at 9.0 s; strong hooks tend to cut by about 5.0 s" needs two numbers:
the video's own value and a typical value for strong hooks. This module precomputes the second one.

Honesty rules built in:
- TRAIN split only, so validation and test videos never shape the advice.
- A feature only gets a benchmark when strong and weak hooks really differ on it: the gap between the
  top-30% and bottom-30% medians must be at least 0.2 of the feature's spread (IQR). For brightness,
  motion or tempo the two groups are almost the same, so a "strong hooks tend to..." number would be noise.
- Counts that are usually 0 (cuts in the first 3 seconds) are compared as a share ("32% of strong hooks
  have at least one"), because the median of both groups is 0.
- These are correlations, not causes: the tips say "tend to", never "will".
Pure pandas: no MLflow or model code, so the app and the tests can use it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

TOP, BOTTOM = 0.7, 0.3  # top 30% and bottom 30% of hooks by ECR
MIN_GAP_IQR = 0.2  # medians must differ by at least this share of the IQR
MIN_GAP_SHARE = 0.05  # shares must differ by at least 5 points
MEDIAN_FEATURES = [
    "duration_s",
    "cuts_per_min",
    "seconds_to_first_cut",
    "motion_first3s",
    "brightness_first3s",
    "contrast_first3s",
    "loudness_db_first3s",
    "loudness_jump_db",
    "silence_share_first3s",
    "tempo_bpm",
    "text_score",
]
SHARE_FEATURES = ["cuts_first3s"]  # "has at least one"


def compute(matrix: pd.DataFrame) -> dict:
    """{feature: {...}} from the feature matrix (needs columns split, ECR and the features)."""
    train = matrix[matrix["split"] == "train"]
    top = train[train["ECR"] >= train["ECR"].quantile(TOP)]
    bottom = train[train["ECR"] <= train["ECR"].quantile(BOTTOM)]
    out: dict = {}
    for f in MEDIAN_FEATURES:
        if f not in train:
            continue
        iqr = float(train[f].quantile(0.75) - train[f].quantile(0.25))
        strong, weak = float(top[f].median()), float(bottom[f].median())
        out[f] = {
            "kind": "median",
            "strong": strong,
            "weak": weak,
            "higher_is_better": strong > weak,
            "meaningful": iqr > 0 and abs(strong - weak) >= MIN_GAP_IQR * iqr,
        }
    for f in SHARE_FEATURES:
        if f not in train:
            continue
        strong, weak = float((top[f] >= 1).mean()), float((bottom[f] >= 1).mean())
        out[f] = {
            "kind": "share_at_least_1",
            "strong": strong,
            "weak": weak,
            "higher_is_better": strong > weak,
            "meaningful": abs(strong - weak) >= MIN_GAP_SHARE,
        }
    out["_about"] = {
        "split": "train",
        "videos": len(train),
        "strong": f"top {round((1 - TOP) * 100)}% by ECR ({len(top)} videos)",
        "weak": f"bottom {round(BOTTOM * 100)}% by ECR ({len(bottom)} videos)",
    }
    return out


def write(matrix_path: str | Path, model_dir: str | Path) -> Path:
    out = Path(model_dir) / "hook_benchmarks.json"
    out.write_text(json.dumps(compute(pd.read_parquet(matrix_path)), indent=2))
    return out


if __name__ == "__main__":
    path = write("data/features/subset_matrix.parquet", "models/serving")
    data = json.loads(path.read_text())
    print(f"wrote {path}")
    for f, b in data.items():
        if not f.startswith("_"):
            flag = "yes" if b["meaningful"] else "no "
            print(f"  {f:24s} strong {b['strong']:8.3f}  weak {b['weak']:8.3f}  used: {flag}")
