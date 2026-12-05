"""LightGBM on all 106k labelled videos, with text and metadata features.

Run:
    uv run python -m virallens.models.train_lgbm

What it does:
1. Builds feature matrices for train / val / test (TF-IDF is fit on TRAIN text only).
2. Runs a series of experiments, each changing ONE setting from a base configuration.
   Every run trains on train, early-stops on val, and is scored on val. All runs go to MLflow
   and results/experiments.md.
3. Picks the winner by VALIDATION SROCC only, then scores it on test ONCE, with a 95% bootstrap interval.
4. Saves the winner to models/lgbm_text.txt and its settings to results/lgbm_best.json.
"""

from __future__ import annotations

import gc
import json
import re
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy import sparse

from virallens.features.tabular import FEATURES as TABULAR
from virallens.features.text import combined_text, fit_tfidf
from virallens.models.evaluate import evaluate, evaluate_with_ci, fmt
from virallens.models.splits import load_splits
from virallens.models.tracking import log_experiment

ROOT = Path(__file__).resolve().parents[3]
FEATURES_DIR = ROOT / "data" / "features"
MODEL_OUT = ROOT / "models" / "lgbm_text.txt"
BEST_OUT = ROOT / "results" / "lgbm_best.json"


@dataclass(frozen=True)
class Config:
    name: str
    use_tfidf: bool = False
    use_minilm: bool = False
    tfidf_max_features: int = 20_000
    objective: str = "regression"  # l2 loss
    learning_rate: float = 0.05
    num_leaves: int = 31
    min_child_samples: int = 50  # a leaf needs at least this many videos: guards against overfitting
    feature_fraction: float = 0.8  # each tree sees 80% of the features: more variety between trees
    lambda_l2: float = 1.0
    extra: dict = field(default_factory=dict)

    def params(self) -> dict:
        return {
            "objective": self.objective,
            "learning_rate": self.learning_rate,
            "num_leaves": self.num_leaves,
            "min_child_samples": self.min_child_samples,
            "feature_fraction": self.feature_fraction,
            "lambda_l2": self.lambda_l2,
            "bagging_fraction": 0.8,
            "bagging_freq": 1,
            "metric": "l2",
            "seed": 42,
            "num_threads": 4,
            "verbosity": -1,
            **self.extra,
        }


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def load_frame() -> pd.DataFrame:
    """Train Ids with label, split, simple features and the combined text."""
    tab = pd.read_parquet(FEATURES_DIR / "tabular.parquet")
    tab = tab[tab["dataset"] == "train"].merge(load_splits(), on="Id")
    text = pd.read_parquet(ROOT / "data" / "parquet" / "train.parquet", columns=["Id", "Title", "Description"])
    text["text"] = combined_text(text["Title"], text["Description"])
    return tab.merge(text[["Id", "text"]], on="Id")


class Matrices:
    """Builds and caches X for each split, so 14 runs don't rebuild TF-IDF 14 times."""

    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.parts = {s: df[df["split"] == s].reset_index(drop=True) for s in ("train", "val", "test")}
        self._tfidf: dict[int, tuple] = {}
        self._minilm = None

    def y(self, split: str) -> np.ndarray:
        return self.parts[split]["ECR"].to_numpy()

    def tfidf(self, max_features: int):
        if max_features not in self._tfidf:
            vec = fit_tfidf(self.parts["train"]["text"], max_features=max_features)  # TRAIN only
            mats = {s: vec.transform(p["text"]) for s, p in self.parts.items()}
            # LightGBM rejects special characters in feature names; keep a readable, unique version.
            names = [
                f"tfidf_{i}_{re.sub(r'[^0-9a-zA-Z_]+', '_', w)}" for i, w in enumerate(vec.get_feature_names_out())
            ]
            self._tfidf[max_features] = (mats, names)
        return self._tfidf[max_features]

    def minilm(self):
        if self._minilm is None:
            emb = pd.read_parquet(FEATURES_DIR / "text_embeddings.parquet")
            cols = [c for c in emb.columns if c.startswith("txt_")]
            emb = emb.set_index("Id")
            self._minilm = ({s: emb.loc[p["Id"], cols].to_numpy(np.float32) for s, p in self.parts.items()}, cols)
        return self._minilm

    def build(self, cfg: Config) -> tuple[dict, list[str]]:
        blocks = {s: [sparse.csr_matrix(p[TABULAR].to_numpy(np.float32))] for s, p in self.parts.items()}
        names = list(TABULAR)
        if cfg.use_tfidf:
            mats, n = self.tfidf(cfg.tfidf_max_features)
            for s in blocks:
                blocks[s].append(mats[s])
            names += n
        if cfg.use_minilm:
            mats, n = self.minilm()
            for s in blocks:
                blocks[s].append(sparse.csr_matrix(mats[s]))
            names += n
        return {s: sparse.hstack(b, format="csr") for s, b in blocks.items()}, names


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------
def train_one(cfg: Config, m: Matrices, params_override: dict | None = None):
    X, names = m.build(cfg)
    params = {**cfg.params(), **(params_override or {})}
    dtrain = lgb.Dataset(X["train"], label=m.y("train"), feature_name=names, free_raw_data=True)
    dval = lgb.Dataset(X["val"], label=m.y("val"), reference=dtrain)
    model = lgb.train(
        params,
        dtrain,
        num_boost_round=5000,
        valid_sets=[dval],
        # Stop when val loss hasn't improved for 100 rounds: the model has started memorising train.
        callbacks=[lgb.early_stopping(100, verbose=False)],
    )
    return model, X, names


def predict(model, X) -> np.ndarray:
    # ECR lives in 0..1: clip predictions into that range.
    return np.clip(model.predict(X, num_iteration=model.best_iteration), 0, 1)


def experiments() -> list[Config]:
    base = Config("lgbm_tabular")
    feature_runs = [
        base,
        replace(base, name="lgbm_tabular+tfidf", use_tfidf=True),
        replace(base, name="lgbm_tabular+minilm", use_minilm=True),
        replace(base, name="lgbm_tabular+tfidf+minilm", use_tfidf=True, use_minilm=True),
    ]
    return feature_runs


def tuning_runs(best: Config) -> list[Config]:
    """One change at a time, starting from the best feature set."""
    b = best.name
    return [
        replace(best, name=f"{b}|leaves=15", num_leaves=15),
        replace(best, name=f"{b}|leaves=63", num_leaves=63),
        replace(best, name=f"{b}|lr=0.02", learning_rate=0.02),
        replace(best, name=f"{b}|min_child=200", min_child_samples=200),
        replace(best, name=f"{b}|feature_frac=0.5", feature_fraction=0.5),
        replace(best, name=f"{b}|l2=10", lambda_l2=10.0),
        replace(best, name=f"{b}|objective=xentropy", objective="cross_entropy"),
        replace(best, name=f"{b}|objective=huber", objective="huber", extra={"alpha": 0.3}),
    ] + ([replace(best, name=f"{b}|tfidf=5k", tfidf_max_features=5_000)] if best.use_tfidf else [])


def run_and_log(cfg: Config, m: Matrices, takeaway_fn) -> dict:
    t = time.time()
    model, X, _ = train_one(cfg, m)
    val = evaluate(m.y("val"), predict(model, X["val"]))
    secs = time.time() - t
    params = {**asdict(cfg), "best_iteration": model.best_iteration, "seconds": round(secs, 1)}
    params.pop("extra")
    log_experiment(
        name=cfg.name,
        model="lightgbm",
        feature_group=feature_group(cfg),
        val=val,
        takeaway=takeaway_fn(cfg, val),
        params=params,
    )
    print(
        f"{cfg.name:45s} val SROCC {val['srocc']:.4f}  PLCC {val['plcc']:.4f}  MAE {val['mae']:.4f}  "
        f"trees {model.best_iteration:4d}  {secs:5.0f}s",
        flush=True,
    )
    del model, X
    gc.collect()
    return val


def feature_group(cfg: Config) -> str:
    return "+".join(["tabular"] + (["tfidf"] if cfg.use_tfidf else []) + (["minilm"] if cfg.use_minilm else []))


def main() -> None:
    m = Matrices(load_frame())
    print(f"train {len(m.parts['train']):,} | val {len(m.parts['val']):,} | test {len(m.parts['test']):,}")
    results: dict[str, tuple[Config, dict]] = {}
    base_srocc = {}

    def takeaway(cfg, val):
        ref = base_srocc.get("ref")
        if ref is None:
            return "Reference run for this round."
        d = val["srocc"] - ref
        verdict = "better" if d > 0.002 else "worse" if d < -0.002 else "about the same"
        return f"{'+' if d >= 0 else ''}{d:.4f} val SROCC vs reference ({verdict})."

    # Round 1: which features?
    for i, cfg in enumerate(experiments()):
        val = run_and_log(cfg, m, takeaway)
        if i == 0:
            base_srocc["ref"] = val["srocc"]
        results[cfg.name] = (cfg, val)
    best_cfg = max(results.values(), key=lambda r: r[1]["srocc"])[0]
    print(f"\nbest feature set on val: {best_cfg.name}\n")

    # Round 2: one setting at a time from the best feature set.
    base_srocc["ref"] = results[best_cfg.name][1]["srocc"]
    for cfg in tuning_runs(best_cfg):
        results[cfg.name] = (cfg, run_and_log(cfg, m, takeaway))

    # Winner by VALIDATION SROCC only. Test is touched once, below.
    winner, winner_val = max(results.values(), key=lambda r: r[1]["srocc"])
    print(f"\nwinner (val SROCC {winner_val['srocc']:.4f}): {winner.name}")
    model, X, names = train_one(winner, m)
    test = evaluate_with_ci(m.y("test"), predict(model, X["test"]))
    print(f"TEST: SROCC {fmt(test)} | PLCC {fmt(test, 'plcc')} | MAE {fmt(test, 'mae')}")
    log_experiment(
        name=f"FINAL {winner.name}",
        model="lightgbm",
        feature_group=feature_group(winner),
        val=winner_val,
        test=test,
        takeaway="Chosen on val SROCC; test scored once.",
        params={"config": winner.name, "best_iteration": model.best_iteration},
    )

    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    model.save_model(str(MODEL_OUT), num_iteration=model.best_iteration)
    cfg_dict = asdict(winner)
    BEST_OUT.write_text(
        json.dumps(
            {
                "config": cfg_dict,
                "val": winner_val,
                "test": test,
                "best_iteration": model.best_iteration,
                "n_features": len(names),
                "all_val_srocc": {k: v[1]["srocc"] for k, v in results.items()},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
