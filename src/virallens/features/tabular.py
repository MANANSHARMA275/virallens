"""Simple, numeric features from the clean tables (no video needed).

Run:
    uv run python -m virallens.features.tabular

Reads   data/parquet/train.parquet, data/parquet/val.parquet
Writes  data/features/tabular.parquet   one row per Id (train + val), numbers only

These are the "simple features" models start from. The text itself (TF-IDF, embeddings)
is handled in virallens.features.text.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
PARQUET = ROOT / "data" / "parquet"
OUT = ROOT / "data" / "features" / "tabular.parquet"

# The feature columns models use (kept in one list so training and serving agree).
# Every model (text-only and video) uses exactly these. Each one is computed the same way for an
# uploaded video as for a training row (same functions, from the title and description only).
FEATURES = [
    "has_title",
    "has_description",
    "title_length",
    "description_length",
    "title_word_count",
    "hashtag_count",
]
SERVING_FEATURES = FEATURES  # kept as a name for older imports: training and serving use one list

# Built for analysis (EDA, bias checks) but NEVER a model feature: it describes which Snapchat server
# hosted the download link, and an uploaded video has no link (train/serve skew; see DECISIONS.md).
HOSTING_ONLY = ["is_bolt_domain"]


def build(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({"Id": df["Id"]})
    out["has_title"] = df["has_title"].astype("int8")
    out["has_description"] = df["has_description"].astype("int8")
    out["title_length"] = df["title_length"].astype("int32")
    out["description_length"] = df["Description"].str.len().fillna(0).astype("int32")
    out["title_word_count"] = df["Title"].str.split().str.len().fillna(0).astype("int32")
    out["hashtag_count"] = df["hashtag_count"].astype("int32")
    # Only two domains exist; one 0/1 column says which. EDA showed bolt-gcdn videos score lower.
    # A missing domain (an uploaded video has no link) counts as "not bolt". Every training row has a link,
    # so this changes nothing there.
    out["is_bolt_domain"] = (df["link_domain"] == "bolt-gcdn.sc-cdn.net").fillna(False).astype("int8")
    return out


def main() -> None:
    cols = [
        "Id",
        "Title",
        "Description",
        "has_title",
        "has_description",
        "title_length",
        "hashtag_count",
        "link_domain",
    ]
    train = pd.read_parquet(PARQUET / "train.parquet", columns=cols + ["ECR"])
    val = pd.read_parquet(PARQUET / "val.parquet", columns=cols)
    parts = [
        build(train).assign(dataset="train", ECR=train["ECR"].to_numpy()),
        build(val).assign(dataset="val", ECR=float("nan")),  # val has no label
    ]
    table = pd.concat(parts, ignore_index=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(OUT, index=False)
    print(
        f"tabular features: {len(table):,} rows ({(table.dataset == 'train').sum():,} train, "
        f"{(table.dataset == 'val').sum():,} val), {len(FEATURES)} features -> {OUT.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
