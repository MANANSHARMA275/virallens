"""Bias check: do missing videos make our subset unrepresentative?

Run:
    uv run python -m virallens.data.bias_check

(a) Snapchat links: how often each ECR decile's links were dead, in the 200-link test.
(b) Our downloaded subset vs the full training set: is the ECR distribution the same?
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
TRAIN = ROOT / "data" / "parquet" / "train.parquet"
SNAP_LOG = ROOT / "data" / "videos" / "download_log_snap.csv"
VIDEO_DIR = ROOT / "data" / "videos"

# The first 20 rows of the Snapchat log were the very first test (not balanced by decile).
# Rows 20 onwards are the 200-link test: 20 links from each decile.
SNAP_TEST_START = 20
PERCENTILES = [0.05, 0.25, 0.50, 0.75, 0.95]


def ks_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Kolmogorov-Smirnov distance: the biggest gap between the two cumulative distributions.

    0 means identical; 1 means completely separate. It answers "what share of videos fall
    below value x?" for every x, and reports the largest difference between the two groups.
    """
    grid = np.sort(np.concatenate([a, b]))
    cdf_a = np.searchsorted(np.sort(a), grid, side="right") / len(a)
    cdf_b = np.searchsorted(np.sort(b), grid, side="right") / len(b)
    return float(np.max(np.abs(cdf_a - cdf_b)))


def snapchat_deaths(train: pd.DataFrame) -> pd.DataFrame:
    log = pd.read_csv(SNAP_LOG, dtype={"Id": str}).iloc[SNAP_TEST_START:]
    log = log.merge(train[["Id", "ECR", "ecr_decile"]], on="Id")
    log["dead"] = log["status"].eq("failed")
    table = log.groupby("ecr_decile").agg(tried=("dead", "size"), dead=("dead", "sum"))
    table["dead_%"] = (table["dead"] / table["tried"] * 100).round(0)
    table.loc["all"] = [
        table["tried"].sum(),
        table["dead"].sum(),
        round(table["dead"].sum() / table["tried"].sum() * 100, 1),
    ]
    print("(a) Snapchat 200-link test: dead links per ECR decile")
    print(table.to_markdown())
    print()
    print(log.groupby("status")["ECR"].agg(["count", "mean", "median"]).round(3).to_markdown())
    return table


def subset_vs_full(train: pd.DataFrame) -> None:
    on_disk = {p.stem for p in VIDEO_DIR.glob("*.mp4")}
    subset = train[train["Id"].isin(on_disk)]
    full_ecr, sub_ecr = train["ECR"].to_numpy(), subset["ECR"].to_numpy()

    stats = pd.DataFrame(
        {
            "full train": [
                len(full_ecr),
                full_ecr.mean(),
                np.median(full_ecr),
                full_ecr.std(),
                *np.quantile(full_ecr, PERCENTILES),
                (full_ecr == 0).mean() * 100,
            ],
            "downloaded subset": [
                len(sub_ecr),
                sub_ecr.mean(),
                np.median(sub_ecr),
                sub_ecr.std(),
                *np.quantile(sub_ecr, PERCENTILES),
                (sub_ecr == 0).mean() * 100,
            ],
        },
        index=["rows", "mean", "median", "std", *[f"p{int(q * 100)}" for q in PERCENTILES], "ECR==0 %"],
    )
    print("\n(b) Downloaded subset vs full training set")
    print(stats.round(3).to_markdown())

    shares = pd.DataFrame(
        {
            "full train %": train["ecr_decile"].value_counts(normalize=True).sort_index() * 100,
            "subset %": subset["ecr_decile"].value_counts(normalize=True).sort_index() * 100,
            "subset videos": subset["ecr_decile"].value_counts().sort_index(),
        }
    ).round(1)
    print("\nShare of videos in each ECR decile")
    print(shares.to_markdown())
    print(f"\nKS distance (0 = identical distributions): {ks_distance(full_ecr, sub_ecr):.3f}")
    # For comparison: the KS distance you'd expect from pure chance for a random sample this size
    # is roughly 1.36 / sqrt(n) (the 5% critical value).
    print(f"Chance level for n={len(sub_ecr)}: about {1.36 / np.sqrt(len(sub_ecr)):.3f}")


def main() -> None:
    train = pd.read_parquet(TRAIN, columns=["Id", "ECR", "ecr_decile"])
    snapchat_deaths(train)
    subset_vs_full(train)


if __name__ == "__main__":
    main()
