"""Turn the raw CSVs into clean Parquet tables.

Run:
    uv run python -m virallens.data.ingest

Reads   data/raw/train_data.csv, data/raw/val_data.csv   (never changed)
Writes  data/parquet/train.parquet, data/parquet/val.parquet

Steps:
1. Read with an explicit schema, so pandas never guesses a type (Id stays text).
2. Clean text: strip spaces; empty text becomes null.
3. Add simple columns: has_title, has_description, title_length, hashtag_count,
   link_domain, and ecr_decile (train only).
4. Write Parquet, then print row counts and checksums so two runs can be compared.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "parquet"

# Explicit schema: the type of every column we expect. "string" is pandas' text type
# that stores missing values as <NA> (a real null), not the float NaN.
SCHEMA = {
    "Id": "string",
    "Title": "string",
    "Description": "string",
    "Download_link": "string",
    "ECR": "float64",
}
TEXT_COLUMNS = ["Title", "Description"]

# The '#' characters were removed from the dataset and replaced by a space:
# "#beach #diving" appears as " beach  diving". So a hashtag looks like a word that
# comes after a space at the very start of the text, or after two or more spaces.
# This is an ESTIMATE; it must be counted on the raw text, before stripping spaces.
HASHTAG_PATTERN = re.compile(r"(?:^ | {2,})(?=\S)")


def read_raw(name: str, has_ecr: bool) -> pd.DataFrame:
    columns = ["Id", "Title", "Description", "Download_link"] + (["ECR"] if has_ecr else [])
    df = pd.read_csv(RAW / name, usecols=columns, dtype={c: SCHEMA[c] for c in columns})
    # Fail loudly if the file has different columns than we expect.
    assert list(df.columns) == columns, f"{name}: unexpected columns {list(df.columns)}"
    return df


def count_hashtags(text) -> int:
    if pd.isna(text):
        return 0
    return len(HASHTAG_PATTERN.findall(text))


def link_domain(url) -> str | None:
    if pd.isna(url) or not url.strip():
        return None
    return urlparse(url.strip()).netloc or None


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # Count hashtags first: stripping spaces would destroy the pattern we rely on.
    title_tags = df["Title"].map(count_hashtags)
    desc_tags = df["Description"].map(count_hashtags)
    df["hashtag_count"] = (title_tags + desc_tags).astype("int32")

    for col in TEXT_COLUMNS + ["Download_link"]:
        stripped = df[col].str.strip()
        # Whitespace-only text carries no information: treat it as missing.
        df[col] = stripped.mask(stripped == "")

    df["has_title"] = df["Title"].notna()
    df["has_description"] = df["Description"].notna()
    # Length in characters after cleaning; 0 when there is no title.
    df["title_length"] = df["Title"].str.len().fillna(0).astype("int32")
    df["link_domain"] = df["Download_link"].map(link_domain).astype("string")

    if "ECR" in df.columns:
        # Same method as the download subset (pd.qcut, 10 groups), so deciles match everywhere.
        df["ecr_decile"] = pd.qcut(df["ECR"], q=10, labels=False).astype("int8")
    return df


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def content_hash(df: pd.DataFrame) -> str:
    # A checksum of the *values* (not the file bytes): proves the data is identical
    # even if a library update changed how the file is laid out on disk.
    row_hashes = pd.util.hash_pandas_object(df, index=False).to_numpy()
    return hashlib.sha256(row_hashes.tobytes()).hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, has_ecr, out_name in [("train_data.csv", True, "train.parquet"), ("val_data.csv", False, "val.parquet")]:
        df = clean(read_raw(name, has_ecr))
        path = OUT / out_name
        # index=False: the row number is not data. Writing over the old file (not appending)
        # is what makes the script idempotent.
        df.to_parquet(path, index=False)
        print(
            f"{out_name}: rows={len(df)}, columns={df.shape[1]}, "
            f"file_sha256={file_sha256(path)[:16]}, content_sha256={content_hash(df)[:16]}"
        )


if __name__ == "__main__":
    main()
