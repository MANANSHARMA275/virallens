"""Text features: the combined title+description text, TF-IDF helpers, and MiniLM embeddings.

Run (embeddings for every train + val Id):
    uv run python -m virallens.features.text

Writes data/features/text_embeddings.parquet: Id + 384 numbers (txt_0 .. txt_383) + has_text.

TF-IDF is NOT precomputed here: its vocabulary must be learned on the train split only,
so it is fit inside the training script (see fit_tfidf).
"""

from __future__ import annotations

import gc
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
PARQUET = ROOT / "data" / "parquet"
OUT = ROOT / "data" / "features" / "text_embeddings.parquet"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"  # small (22M parameters), 384 numbers per text
BATCH = 256


def combined_text(title: pd.Series, description: pd.Series) -> pd.Series:
    """'title. description', skipping missing parts. Empty string when both are missing."""
    t = title.fillna("").str.strip()
    d = description.fillna("").str.strip()
    both = (t != "") & (d != "")
    return (t + np.where(both, ". ", "") + d).str.strip()


def fit_tfidf(train_text: pd.Series, max_features: int = 20_000, min_df: int = 5):
    """Learn a TF-IDF vocabulary on TRAIN text only; returns the fitted vectorizer.

    TF-IDF turns text into one number per word: high when the word is frequent in this text
    but rare across all texts. min_df=5 ignores words seen in fewer than 5 videos (too rare to learn from).
    ngram_range=(1, 2) also counts word pairs ("red heart").
    """
    from sklearn.feature_extraction.text import TfidfVectorizer

    vec = TfidfVectorizer(
        max_features=max_features,
        min_df=min_df,
        ngram_range=(1, 2),
        sublinear_tf=True,
        lowercase=True,
        dtype=np.float32,
    )
    vec.fit(train_text)
    return vec


def features_matrix(tab: np.ndarray, texts, minilm: np.ndarray, tfidf):
    """Tabular + TF-IDF + MiniLM, in the one column order the text model knows.

    Lives here (not in models/text_model.py) because the app needs it too: the server image installs
    only the serving packages, and importing the training module would pull in MLflow (seen 5 Dec: every
    analysis in Docker failed with "No module named 'mlflow'")."""
    from scipy import sparse

    return sparse.hstack(
        [sparse.csr_matrix(np.asarray(tab, np.float32)), tfidf.transform(texts), sparse.csr_matrix(minilm)],
        format="csr",
    )


def device() -> str:
    import torch

    # MPS = Apple's GPU. Fall back to CPU anywhere else.
    return "mps" if torch.backends.mps.is_available() else "cpu"


def load_model(dev: str | None = None):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, device=dev or device())


def embed(texts: list[str], batch_size: int = BATCH, model=None) -> np.ndarray:
    """Sentence embeddings, one 384-number row per text. Empty texts get all zeros.

    model: pass an already-loaded model (the serving app keeps one in memory); by default a model
    is loaded for this call and freed afterwards (batch jobs on the 8 GB Mac).
    """
    owns_model = model is None
    if owns_model:
        model = load_model()
    out = np.zeros((len(texts), model.get_embedding_dimension()), dtype=np.float32)
    idx = [i for i, t in enumerate(texts) if t]
    # normalize_embeddings=True: every vector has length 1, so dot product = cosine similarity.
    if idx:  # all-empty input: nothing to encode, everything stays zero
        vecs = model.encode(
            [texts[i] for i in idx],
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        out[idx] = vecs.astype(np.float32)
    if owns_model:
        del model
        gc.collect()  # 8 GB Mac: free the model before the next step
    return out


def main() -> None:
    cols = ["Id", "Title", "Description"]
    df = pd.concat(
        [
            pd.read_parquet(PARQUET / "train.parquet", columns=cols),
            pd.read_parquet(PARQUET / "val.parquet", columns=cols),
        ],
        ignore_index=True,
    )
    texts = combined_text(df["Title"], df["Description"]).tolist()
    start = time.time()
    vecs = embed(texts)
    emb = pd.DataFrame(vecs, columns=[f"txt_{i}" for i in range(vecs.shape[1])])
    emb.insert(0, "Id", df["Id"].to_numpy())
    emb["has_text"] = np.array([bool(t) for t in texts], dtype="int8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    emb.to_parquet(OUT, index=False)
    print(
        f"embedded {emb['has_text'].sum():,} non-empty texts of {len(emb):,} on {device()} "
        f"in {time.time() - start:.0f} s -> {OUT.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
