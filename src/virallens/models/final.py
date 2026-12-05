"""Phase E finish: LightGBM vs fusion vs their average on the video subset, pick the app's model,
and save everything the app needs (the "serving bundle") to models/serving/.

Run (after ablation.py and fusion.py):
    uv run python -m virallens.models.final                  # features: --group no_speech (default)
    uv run python -m virallens.models.final --group all      # include the Whisper speech features

Steps
1. LightGBM on the chosen feature group (same settings and splits as the ablation).
2. Two more LightGBM models for the 10th and 90th percentile -> an 80% range.
3. Conformal calibration: on the VALIDATION set, measure how far outside the range true scores fall,
   and widen every range by that amount, so about 80% of new videos land inside (the C7 range was a
   little over-confident: 77% instead of 80%).
4. Final table: LightGBM vs fusion vs the average of the two, all on the same test videos, with 95% CIs.
5. Choice: the best validation SROCC wins, but LightGBM is kept unless another model beats it by more
   than CHOICE_MARGIN (it's simpler, explainable with SHAP, and the test set is small).
6. Bundle: the 3 LightGBM models, the fitted PCAs, a FAISS index of the 4,500 videos' CLIP vectors
   with only their STATS (decile, duration, cuts, audio; no Ids, titles or links), and meta.json.

Writes results/final_table.md, results/final.json and models/serving/*.
"""

from __future__ import annotations

import argparse
import json
import math
import pickle
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from virallens.features.tabular import SERVING_FEATURES
from virallens.models.ablation import HANDCRAFTED, PARAMS, SUBSET, build_groups, fit_pcas, fit_predict, load_subset
from virallens.models.evaluate import evaluate, evaluate_with_ci, fmt

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
BUNDLE = ROOT / "models" / "serving"
FUSION_PREDS = RESULTS / "fusion_preds.parquet"
FUSION_MODEL = ROOT / "models" / "fusion.pt"
LEVEL = 0.80  # the range should contain the true score for 80% of videos
CHOICE_MARGIN = 0.01  # another model must beat LightGBM's val SROCC by more than this to replace it


def conformal_offset(y: np.ndarray, lo: np.ndarray, hi: np.ndarray, level: float = LEVEL) -> float:
    """How much to widen [lo, hi] so that `level` of these videos fall inside (split-conformal, CQR).

    For each video, the "miss" is how far the truth lies outside its range (negative when inside).
    The level-quantile of the misses is the widening needed. The (n + 1) correction makes the
    guarantee hold for a NEW video, not just for these ones.
    """
    miss = np.maximum(lo - y, y - hi)
    n = len(y)
    q = min(1.0, math.ceil((n + 1) * level) / n)
    return float(np.quantile(miss, q, method="higher"))


def coverage_ci(y, lo, hi, seed: int = 42) -> dict:
    inside = (y >= lo) & (y <= hi)
    rng = np.random.default_rng(seed)
    boots = [inside[rng.integers(0, len(y), len(y))].mean() for _ in range(1000)]
    return {
        "coverage": float(inside.mean()),
        "coverage_lo": float(np.percentile(boots, 2.5)),
        "coverage_hi": float(np.percentile(boots, 97.5)),
        "mean_width": float(np.mean(hi - lo)),
    }


def similar_stats(df: pd.DataFrame) -> tuple[np.ndarray, pd.DataFrame]:
    """CLIP vectors of all subset videos + the few stats the app may show about them."""
    train = pd.read_parquet(ROOT / "data" / "parquet" / "train.parquet", columns=["Id", "ecr_decile"])
    s = df[["Id", "duration_s", "cuts_first3s", "has_audio"] + [c for c in df.columns if c.startswith("clip_all_")]]
    s = s.merge(train, on="Id")
    vecs = np.ascontiguousarray(s[[c for c in s.columns if c.startswith("clip_all_")]].to_numpy(np.float32))
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    stats = pd.DataFrame(
        {
            "hook_decile": s["ecr_decile"].astype(int) + 1,  # 1 = weakest tenth of hooks, 10 = strongest
            "duration_s": s["duration_s"].round(1),
            "cuts_first3s": s["cuts_first3s"].astype(int),
            "has_audio": s["has_audio"].astype(int),
        }
    )  # deliberately no Id: the app must never point at other people's videos
    return vecs, stats


def main(group: str) -> None:
    import faiss

    df = load_subset()
    pcas = fit_pcas(df)
    X, groups = build_groups(df, pcas)
    X.to_parquet(SUBSET, index=False)  # the training rows made with exactly the PCAs the app will use
    cols = groups[group]
    print(f"group {group}: {len(cols)} features; videos per split {X['split'].value_counts().to_dict()}")

    # 1-2. point model + two quantile models
    point, parts, pred = fit_predict(X, cols)
    q_models, q_pred = {}, {}
    for alpha in (0.1, 0.9):
        q_models[alpha], _, q_pred[alpha] = fit_predict(
            X, cols, {**PARAMS, "objective": "quantile", "alpha": alpha, "metric": "quantile"}
        )
    y = {s: parts[s]["ECR"].to_numpy() for s in ("val", "test")}

    def raw_range(split):
        a, b = q_pred[0.1][split], q_pred[0.9][split]
        return np.minimum(a, b), np.maximum(a, b)  # trained separately, so very rarely crossed: sort

    # 3. conformal widening, measured on val, checked on test
    offset = conformal_offset(y["val"], *raw_range("val"))
    lo_t, hi_t = raw_range("test")
    before = coverage_ci(y["test"], lo_t, hi_t)
    after = coverage_ci(y["test"], np.clip(lo_t - offset, 0, 1), np.clip(hi_t + offset, 0, 1))
    print(
        f"80% range on test: raw {before['coverage']:.3f} -> calibrated {after['coverage']:.3f} "
        f"[{after['coverage_lo']:.3f}, {after['coverage_hi']:.3f}], "
        f"offset {offset:+.3f}, width {after['mean_width']:.2f}"
    )

    # 4. LightGBM vs fusion vs average, video by video on the same rows
    rows = {}
    lgb_preds = {s: pd.DataFrame({"Id": parts[s]["Id"].to_numpy(), "lgbm": pred[s]}) for s in ("val", "test")}
    has_fusion = FUSION_PREDS.exists()
    for s in ("val", "test"):
        if has_fusion:
            fu = pd.read_parquet(FUSION_PREDS).rename(columns={"pred": "fusion"})[["Id", "fusion"]]
            lgb_preds[s] = lgb_preds[s].merge(fu, on="Id", how="left")
            lgb_preds[s]["average"] = (lgb_preds[s]["lgbm"] + lgb_preds[s]["fusion"]) / 2
        lgb_preds[s]["ECR"] = parts[s]["ECR"].to_numpy()
    for name in ["lgbm"] + (["fusion", "average"] if has_fusion else []):
        rows[name] = {
            "val": evaluate(lgb_preds["val"]["ECR"], lgb_preds["val"][name]),
            "test": evaluate_with_ci(lgb_preds["test"]["ECR"], lgb_preds["test"][name]),
        }

    # 5. the choice
    best = max(rows, key=lambda k: rows[k]["val"]["srocc"])
    choice = best if rows[best]["val"]["srocc"] > rows["lgbm"]["val"]["srocc"] + CHOICE_MARGIN else "lgbm"
    print("choice:", choice, {k: round(v["val"]["srocc"], 3) for k, v in rows.items()})

    names = {"lgbm": f"LightGBM ({group})", "fusion": "Fusion MLP (PyTorch)", "average": "Average of the two"}
    n_test = len(parts["test"])
    lines = [
        "# Final comparison: the video subset\n",
        f"Same splits for every model: {len(parts['train']):,} train / {len(parts['val']):,} val / "
        f"{n_test:,} test videos "
        "(the downloaded videos that have every feature). Chosen on validation; test scored once. "
        "Brackets are 95% bootstrap intervals.\n",
        "| Model | Val SROCC | Test SROCC [95% CI] | Test PLCC [95% CI] | Test MAE [95% CI] |",
        "| --- | --- | --- | --- | --- |",
    ]
    for k, r in rows.items():
        bold = "**" if k == choice else ""
        lines.append(
            f"| {bold}{names[k]}{bold} | {r['val']['srocc']:.3f} | {bold}{fmt(r['test'])}{bold} | "
            f"{fmt(r['test'], 'plcc')} | {fmt(r['test'], 'mae')} |"
        )
    lines += [
        "",
        f"**Chosen for the app: {names[choice]}.** Rule: best validation SROCC, but LightGBM stays unless another "
        f"model beats it by more than {CHOICE_MARGIN} (simpler, explainable with SHAP).",
        "",
        f"**80% range** (LightGBM quantile models at 10% and 90%, then conformal calibration on validation): "
        f"test coverage {before['coverage']:.1%} before calibration -> **{after['coverage']:.1%} "
        f"[{after['coverage_lo']:.1%}, {after['coverage_hi']:.1%}]** after, average width {after['mean_width']:.2f} "
        f"(widened by {offset:+.3f} on each side).",
    ]
    (RESULTS / "final_table.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

    # 6. the serving bundle
    BUNDLE.mkdir(parents=True, exist_ok=True)
    point.save_model(str(BUNDLE / "lgbm_point.txt"), num_iteration=point.best_iteration)
    q_models[0.1].save_model(str(BUNDLE / "lgbm_q10.txt"), num_iteration=q_models[0.1].best_iteration)
    q_models[0.9].save_model(str(BUNDLE / "lgbm_q90.txt"), num_iteration=q_models[0.9].best_iteration)
    with open(BUNDLE / "pcas.pkl", "wb") as f:
        pickle.dump(pcas, f)
    if choice != "lgbm":
        shutil.copy(FUSION_MODEL, BUNDLE / "fusion.pt")
    vecs, stats = similar_stats(df)
    index = faiss.IndexFlatIP(vecs.shape[1])
    index.add(vecs)
    faiss.write_index(index, str(BUNDLE / "similar.faiss"))
    stats.to_parquet(BUNDLE / "similar_stats.parquet", index=False)
    meta = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "group": group,
        "columns": cols,
        "choice": choice,
        "tabular": SERVING_FEATURES,
        "handcrafted": HANDCRAFTED,
        "uses_speech": any(c.startswith("speech_") or c == "has_speech" for c in cols),
        "conformal_offset": offset,
        "level": LEVEL,
        "n_videos": {s: int(len(parts[s])) for s in ("train", "val", "test")},
        "metrics": {
            k: {"val_srocc": r["val"]["srocc"], **{f"test_{m}": v for m, v in r["test"].items()}}
            for k, r in rows.items()
        },
        "range_test": after,
        "range_test_raw": before,
        "similar_videos": int(index.ntotal),
    }
    (BUNDLE / "meta.json").write_text(json.dumps(meta, indent=2))
    (RESULTS / "final.json").write_text(json.dumps({k: v for k, v in meta.items() if k != "columns"}, indent=2))
    print(f"bundle -> {BUNDLE.relative_to(ROOT)}: {sorted(p.name for p in BUNDLE.iterdir())}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="no_speech", help="feature group from ablation.py")
    main(ap.parse_args().group)
