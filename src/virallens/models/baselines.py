"""Simple baselines: the scores any real model has to beat.

Run:
    uv run python -m virallens.models.baselines

1. constant_0.5     always predict 0.5 (ECR is a rank, so 0.5 is the average video)
2. mean_by_title    predict the train-set mean ECR of videos with / without a title
3. mean_by_hashtag  predict the train-set mean ECR of the video's hashtag-count bucket

Group means are learned on the TRAIN split only, then applied to val and test.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from virallens.models.evaluate import evaluate, evaluate_with_ci, fmt
from virallens.models.splits import load_splits
from virallens.models.tracking import log_experiment

ROOT = Path(__file__).resolve().parents[3]
FEATURES = ROOT / "data" / "features" / "tabular.parquet"
OUT = ROOT / "results" / "baselines.json"


def hashtag_bucket(n: pd.Series) -> pd.Series:
    return pd.cut(n, bins=[-1, 0, 1, 3, 6, 1000], labels=["0", "1", "2-3", "4-6", "7+"]).astype(str)


def load() -> pd.DataFrame:
    df = pd.read_parquet(FEATURES)
    df = df[df["dataset"] == "train"].merge(load_splits(), on="Id")
    df["hashtag_bucket"] = hashtag_bucket(df["hashtag_count"])
    return df


def group_mean_predict(train: pd.DataFrame, other: pd.DataFrame, col: str) -> np.ndarray:
    means = train.groupby(col)["ECR"].mean()
    # A group never seen in train falls back to the overall train mean.
    return other[col].map(means).fillna(train["ECR"].mean()).to_numpy()


def main() -> None:
    df = load()
    tr, va, te = (df[df["split"] == s] for s in ("train", "val", "test"))
    baselines = {
        "constant_0.5": (lambda part: np.full(len(part), 0.5), "none"),
        "mean_by_title": (lambda part: group_mean_predict(tr, part, "has_title"), "has_title"),
        "mean_by_hashtag": (lambda part: group_mean_predict(tr, part, "hashtag_bucket"), "hashtag_bucket"),
    }
    results = {}
    for name, (predict, group) in baselines.items():
        val = evaluate(va["ECR"], predict(va))
        test = evaluate_with_ci(te["ECR"], predict(te))
        results[name] = {"val": val, "test": test}
        takeaway = {
            "constant_0.5": "No ranking at all (SROCC undefined); MAE about 0.25 is the floor to beat.",
            "mean_by_title": "One yes/no fact already ranks videos better than chance.",
            "mean_by_hashtag": "Five hashtag buckets: a slightly finer version of the title signal.",
        }[name]
        log_experiment(name=name, model="baseline", feature_group=group, val=val, test=test, takeaway=takeaway)
        print(
            f"{name:16s} val SROCC {fmt(val)} | test SROCC {fmt(test)} | test PLCC {fmt(test, 'plcc')} "
            f"| test MAE {fmt(test, 'mae')}"
        )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
