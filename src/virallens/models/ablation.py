"""Ablation on the downloaded-video subset: which kind of information predicts ECR?

Run (after handcrafted + embeddings features exist):
    uv run python -m virallens.models.ablation

Same splits (from data/splits.parquet) and metrics for every group. Feature groups:
  text         6 simple text features + title/description MiniLM embedding (PCA to 32)
               (not the link-domain flag: an uploaded video has no link, so the app can't use it)
  handcrafted  video + audio features (duration, cuts, motion, brightness, loudness, ...)
  clip         CLIP image embedding of the whole video (PCA to 32)
  speech       Whisper transcript MiniLM embedding (PCA to 16) + has_speech
  video        handcrafted + clip (what the app knows when there's no title or description)
  no_speech    everything except speech (does the app need Whisper at all?)
  all          everything above together

PCA is fit on the TRAIN rows only. LightGBM uses settings for small data (few leaves, many rows per leaf),
early-stops on val, and is scored on val (for choosing) and test (with 95% intervals, for reporting).
Writes results/ablation.json and the shared subset table data/features/subset_matrix.parquet.
"""

from __future__ import annotations

import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from virallens.features.pca import PCA, apply_pcas, fit_pcas  # noqa: F401  (PCA kept for type hints)
from virallens.features.tabular import SERVING_FEATURES as TABULAR
from virallens.models.evaluate import evaluate, evaluate_with_ci, fmt
from virallens.models.splits import load_splits
from virallens.models.tracking import log_experiment

ROOT = Path(__file__).resolve().parents[3]
FEAT = ROOT / "data" / "features"
OUT = ROOT / "results" / "ablation.json"
SUBSET = FEAT / "subset_matrix.parquet"

HANDCRAFTED = [
    "duration_s",
    # no "fps": it describes how the file was encoded, not the content (train/serve skew; DECISIONS.md)
    "is_vertical",
    "cuts",
    "cuts_per_min",
    "cuts_first3s",
    "seconds_to_first_cut",
    "motion",
    "motion_first3s",
    "brightness_first3s",
    "brightness",
    "contrast_first3s",
    "has_audio",
    "loudness_db_first3s",
    "loudness_db_rest",
    "loudness_jump_db",
    "silence_share",
    "silence_share_first3s",
    "tempo_bpm",
]

PARAMS = {
    "objective": "regression",
    "learning_rate": 0.03,
    "num_leaves": 15,
    "min_child_samples": 30,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "lambda_l2": 5.0,
    "metric": "l2",
    "seed": 42,
    "num_threads": 4,
    "verbosity": -1,
}


def load_subset() -> pd.DataFrame:
    """One row per downloaded video that has every feature type, with its split and ECR."""
    tab = pd.read_parquet(FEAT / "tabular.parquet")
    tab = tab[tab["dataset"] == "train"].drop(columns="dataset")
    txt = pd.read_parquet(FEAT / "text_embeddings.parquet")
    hand = pd.read_parquet(FEAT / "handcrafted.parquet")
    emb = pd.read_parquet(FEAT / "embeddings.parquet")
    df = (
        hand.drop(columns=[c for c in ("width", "height") if c in hand.columns])
        .merge(emb, on="Id")
        .merge(tab, on="Id")
        .merge(txt, on="Id")
        .merge(load_splits(), on="Id")
    )
    return df


def build_groups(df: pd.DataFrame, pcas: dict[str, PCA] | None = None) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    blocks = apply_pcas(df, pcas or fit_pcas(df))
    X = pd.concat([df[["Id", "split", "ECR"] + TABULAR + HANDCRAFTED + ["has_speech"]]] + blocks, axis=1)
    groups = {
        "text": TABULAR + list(blocks[0].columns),
        "handcrafted": HANDCRAFTED,
        "clip": list(blocks[1].columns),
        "speech": list(blocks[2].columns) + ["has_speech"],
    }
    groups["video"] = groups["handcrafted"] + groups["clip"]
    groups["no_speech"] = groups["text"] + groups["handcrafted"] + groups["clip"]
    groups["all"] = groups["no_speech"] + groups["speech"]
    return X, groups


def fit_predict(X: pd.DataFrame, cols: list[str], params: dict = PARAMS):
    """Train on train, early-stop on val, predict every split (clipped to 0..1, the range of ECR)."""
    parts = {s: X[X["split"] == s] for s in ("train", "val", "test")}
    dtrain = lgb.Dataset(parts["train"][cols], label=parts["train"]["ECR"])
    dval = lgb.Dataset(parts["val"][cols], label=parts["val"]["ECR"], reference=dtrain)
    model = lgb.train(
        params, dtrain, num_boost_round=3000, valid_sets=[dval], callbacks=[lgb.early_stopping(100, verbose=False)]
    )
    pred = {s: np.clip(model.predict(p[cols], num_iteration=model.best_iteration), 0, 1) for s, p in parts.items()}
    return model, parts, pred


def main() -> None:
    df = load_subset()
    X, groups = build_groups(df)
    X.to_parquet(SUBSET, index=False)
    print("subset per split:", X["split"].value_counts().to_dict())
    results = {}
    for name, cols in groups.items():
        model, parts, pred = fit_predict(X, cols)
        val = evaluate(parts["val"]["ECR"], pred["val"])
        test = evaluate_with_ci(parts["test"]["ECR"], pred["test"])
        results[name] = {"val": val, "test": test, "n_features": len(cols), "trees": model.best_iteration}
        log_experiment(
            name=f"subset {name}",
            model="lightgbm (subset)",
            feature_group=name,
            val=val,
            test=test,
            takeaway=f"{len(cols)} features, {model.best_iteration} trees.",
            params={"n_features": len(cols), "best_iteration": model.best_iteration},
            experiment="virallens-subset",
        )
        print(
            f"{name:12s} {len(cols):3d} feats | val SROCC {val['srocc']:.3f} | test SROCC {fmt(test)} | "
            f"PLCC {fmt(test, 'plcc')} | MAE {test['mae']:.3f}",
            flush=True,
        )
    OUT.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
