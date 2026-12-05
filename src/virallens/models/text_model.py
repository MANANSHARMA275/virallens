"""The text-only model, retrained without hosting features, plus out-of-fold scores for the video models.

Run:
    uv run python -m virallens.models.text_model

1. Same settings as the best text run (results/lgbm_best.json: tabular + TF-IDF + MiniLM, lr 0.02), but
   with the cleaned feature list (no link-domain flag). Trained on the full train split, early-stopped
   on val, scored on val and once on test. Old vs new numbers go to results/text_model.json.
2. Out-of-fold (OOF) scores. The video models use the text model's score as one input. If a train video
   got its score from a model that had seen that video's label, the score would be too good on train
   and the video model would learn to trust it too much. So the train split is cut into 5 folds; each
   fold is scored by a model trained on the other 4 (its own TF-IDF too, and the full model's number of
   trees, with no peeking at val). Val and test rows are scored by the full model, exactly as an upload
   will be in the app.
   -> data/features/text_scores.parquet (Id, split, text_score) for every labelled row.
3. Saves the full model + TF-IDF for the app: models/text/ (lgbm_text.txt, tfidf.pkl, meta.json).
"""

from __future__ import annotations

import gc
import json
import pickle
import time
from datetime import date
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.model_selection import KFold

from virallens.features.tabular import FEATURES as TABULAR
from virallens.features.text import fit_tfidf
from virallens.models.evaluate import evaluate, evaluate_with_ci, fmt
from virallens.models.train_lgbm import FEATURES_DIR, Config, load_frame

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "models" / "text"
SCORES = FEATURES_DIR / "text_scores.parquet"
RESULT = ROOT / "results" / "text_model.json"
N_FOLDS = 5
# The winner of the earlier search (results/lgbm_best.json), unchanged apart from the feature list.
CONFIG = Config("text_final", use_tfidf=True, use_minilm=True, learning_rate=0.02)


def minilm_lookup() -> pd.DataFrame:
    emb = pd.read_parquet(FEATURES_DIR / "text_embeddings.parquet")
    return emb.set_index("Id")[[c for c in emb.columns if c.startswith("txt_")]]


def features_matrix(tab: np.ndarray, texts, minilm: np.ndarray, tfidf):
    """Tabular + TF-IDF + MiniLM, in the one column order the text model knows. Shared with the app
    (serving/pipeline.py), so an upload's text-model input is built exactly like a training row's."""
    return sparse.hstack(
        [sparse.csr_matrix(np.asarray(tab, np.float32)), tfidf.transform(texts), sparse.csr_matrix(minilm)],
        format="csr",
    )


def matrix(rows: pd.DataFrame, tfidf, emb: pd.DataFrame):
    return features_matrix(
        rows[TABULAR].to_numpy(np.float32), rows["text"], emb.loc[rows["Id"]].to_numpy(np.float32), tfidf
    )


def fit(train: pd.DataFrame, emb: pd.DataFrame, rounds: int | None = None, val: pd.DataFrame | None = None):
    """TF-IDF fit on these train rows only, then LightGBM (early stopping on val, or a fixed number of trees)."""
    tfidf = fit_tfidf(train["text"], max_features=CONFIG.tfidf_max_features)
    dtrain = lgb.Dataset(matrix(train, tfidf, emb), label=train["ECR"].to_numpy(), free_raw_data=True)
    if val is not None:
        dval = lgb.Dataset(matrix(val, tfidf, emb), label=val["ECR"].to_numpy(), reference=dtrain)
        model = lgb.train(
            CONFIG.params(), dtrain, 5000, valid_sets=[dval], callbacks=[lgb.early_stopping(100, verbose=False)]
        )
    else:
        model = lgb.train(CONFIG.params(), dtrain, rounds)
    return model, tfidf


def score(model, tfidf, rows, emb) -> np.ndarray:
    return np.clip(model.predict(matrix(rows, tfidf, emb), num_iteration=model.best_iteration or None), 0, 1)


def main() -> None:
    t0 = time.time()
    df = load_frame()  # load_splits() inside: near-duplicate drops already applied
    emb = minilm_lookup()
    parts = {s: df[df["split"] == s].reset_index(drop=True) for s in ("train", "val", "test")}
    print({s: len(p) for s, p in parts.items()}, "| features:", TABULAR, flush=True)

    # 1. Full model
    model, tfidf = fit(parts["train"], emb, val=parts["val"])
    rounds = model.best_iteration
    preds = {s: score(model, tfidf, parts[s], emb) for s in ("val", "test")}
    val = evaluate(parts["val"]["ECR"].to_numpy(), preds["val"])
    test = evaluate_with_ci(parts["test"]["ECR"].to_numpy(), preds["test"])  # test: scored once, here
    print(f"full model: {rounds} trees | val SROCC {val['srocc']:.4f} | TEST {fmt(test)}  ({time.time() - t0:.0f}s)")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    model.save_model(str(OUT_DIR / "lgbm_text.txt"), num_iteration=rounds)
    with open(OUT_DIR / "tfidf.pkl", "wb") as f:
        pickle.dump(tfidf, f)
    del model, tfidf
    gc.collect()

    # 2. Out-of-fold scores for train rows
    oof = np.full(len(parts["train"]), np.nan)
    folds = KFold(N_FOLDS, shuffle=True, random_state=42)
    for k, (fit_idx, out_idx) in enumerate(folds.split(parts["train"])):
        m, tf = fit(parts["train"].iloc[fit_idx], emb, rounds=rounds)
        oof[out_idx] = score(m, tf, parts["train"].iloc[out_idx], emb)
        print(f"  fold {k + 1}/{N_FOLDS} done ({time.time() - t0:.0f}s)", flush=True)
        del m, tf
        gc.collect()
    oof_eval = evaluate(parts["train"]["ECR"].to_numpy(), oof)
    print(f"OOF on train: SROCC {oof_eval['srocc']:.4f} (should be close to val, not higher)")

    scores = pd.concat(
        [
            parts["train"][["Id", "split"]].assign(text_score=oof),
            parts["val"][["Id", "split"]].assign(text_score=preds["val"]),
            parts["test"][["Id", "split"]].assign(text_score=preds["test"]),
        ]
    )
    scores.to_parquet(SCORES, index=False)

    old = json.loads((ROOT / "results" / "lgbm_best.json").read_text())
    result = {
        "features": {"tabular": TABULAR, "tfidf_max_features": CONFIG.tfidf_max_features, "minilm": 384},
        "trees": rounds,
        "n": {s: len(p) for s, p in parts.items()},
        "new": {"val": val, "test": test, "oof_train": oof_eval},
        "old_with_link_domain": {"val": old["val"], "test": old["test"]},
        "seconds": round(time.time() - t0),
    }
    RESULT.write_text(json.dumps(result, indent=2))
    (OUT_DIR / "meta.json").write_text(
        json.dumps({**result, "date": str(date.today()), "config": "tabular + TF-IDF 20k + MiniLM, lr 0.02"}, indent=2)
    )
    print(f"wrote {SCORES.relative_to(ROOT)}, {OUT_DIR.relative_to(ROOT)}/, {RESULT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
