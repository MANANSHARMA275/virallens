"""Phase E: ablation on the video subset, pick the app's model, score test ONCE, save the app bundle.

Run (after text_model.py has written data/features/text_scores.parquet):
    uv run python -m virallens.models.final

Rules (from the project plan):
- One set of video splits for every model: load_splits() (near-duplicate drops applied) -> 3,136 / 683 / 680.
- PCA for CLIP and Whisper (32 numbers each) fitted on TRAIN only.
- Every ablation row is scored on the SAME val videos. Tuning is a tiny grid, chosen on val.
    A always 0.5 (MAE only)          B text-only (the text model's score)
    C handcrafted video + audio      D C + text score (out-of-fold on train)
    E D + CLIP                       F E + Whisper speech (+ has_speech)
    G PyTorch fusion MLP on all inputs
- Choice on val Spearman only. If PyTorch beats the best LightGBM by less than 0.01, take the LightGBM.
- 80% range: LightGBM quantile models (10% / 90%), widened by split-conformal on val residuals.
- "Too close to call": from val pairs, the smallest predicted difference at which the model orders
  pairs correctly at least 65% of the time.
- Test is touched ONCE, at the end: the chosen model, text-only and handcrafted-only, with bootstrap CIs.
- Same-creator check: test Spearman on all test videos vs only those whose nearest TRAIN video has
  CLIP cosine below 0.90.
Writes results/final.json, results/final_table.md, a section in results/experiments.md, and the app
bundle in models/serving/ (models, PCAs, text model, meta.json with features, metrics, git hash, date).
"""

from __future__ import annotations

import json
import math
import pickle
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from itertools import product
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from virallens.features.pca import apply_pcas, fit_pcas
from virallens.models.ablation import HANDCRAFTED, PARAMS, load_subset
from virallens.models.evaluate import evaluate, evaluate_with_ci, fmt

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
BUNDLE = ROOT / "models" / "serving"
TEXT_MODEL_DIR = ROOT / "models" / "text"
TEXT_SCORES = ROOT / "data" / "features" / "text_scores.parquet"
MATRIX = ROOT / "data" / "features" / "subset_matrix.parquet"  # model inputs per video (for the parity test)
OFFLINE_PREDS = ROOT / "data" / "features" / "final_preds.parquet"  # offline predictions (parity test)
LEVEL = 0.80  # the range should contain the true score for 80% of videos
CHOICE_MARGIN = 0.01  # PyTorch must beat the best LightGBM by at least this on val to be chosen
PAIR_ACCURACY = 0.65  # "too close to call" below the difference where pairs are ordered right 65% of the time
SAME_CREATOR_COSINE = 0.90
GRID = [  # tiny on purpose: ~3,000 training videos, and the val set picks among these
    {"num_leaves": nl, "min_child_samples": mc} for nl, mc in product((7, 15), (20, 50))
]
# Each row in full (the ablation labels say only what the row ADDS to the one above).
FULL_NAMES = {
    "C": "LightGBM on hand-made video + audio features",
    "D": "LightGBM on video + audio features and the text score",
    "E": "LightGBM on video + audio, text score and visual content (CLIP)",
    "F": "LightGBM on video + audio, text score, visual content (CLIP) and speech (Whisper)",
}
FUSION_GRID = [{"hidden": 32, "dropout": 0.3}, {"hidden": 64, "dropout": 0.3}, {"hidden": 32, "dropout": 0.5}]


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def load() -> tuple[pd.DataFrame, dict, dict[str, list[str]]]:
    df = load_subset().merge(pd.read_parquet(TEXT_SCORES)[["Id", "text_score"]], on="Id")
    pcas = fit_pcas(df)  # TRAIN rows only
    clip_pc, speech_pc = apply_pcas(df, pcas)
    df = pd.concat([df, clip_pc, speech_pc], axis=1)
    rows = {
        "C": HANDCRAFTED,
        "D": HANDCRAFTED + ["text_score"],
        "E": HANDCRAFTED + ["text_score"] + list(clip_pc.columns),
        "F": HANDCRAFTED + ["text_score"] + list(clip_pc.columns) + list(speech_pc.columns) + ["has_speech"],
    }
    return df, pcas, rows


def split(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {s: df[df["split"] == s].reset_index(drop=True) for s in ("train", "val", "test")}


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def fit_lgbm(parts, cols, extra: dict | None = None, objective: dict | None = None):
    params = {**PARAMS, **(extra or {}), **(objective or {})}
    dtrain = lgb.Dataset(parts["train"][cols], label=parts["train"]["ECR"])
    dval = lgb.Dataset(parts["val"][cols], label=parts["val"]["ECR"], reference=dtrain)
    return lgb.train(params, dtrain, 3000, valid_sets=[dval], callbacks=[lgb.early_stopping(100, verbose=False)])


def lgbm_predict(model, X) -> np.ndarray:
    return np.clip(model.predict(X, num_iteration=model.best_iteration), 0, 1)


def tune(parts, cols) -> tuple[lgb.Booster, dict, dict]:
    """Every GRID setting trained on train, scored on val; the best val SROCC wins."""
    best = None
    for g in GRID:
        m = fit_lgbm(parts, cols, g)
        v = evaluate(parts["val"]["ECR"], lgbm_predict(m, parts["val"][cols]))
        if best is None or v["srocc"] > best[2]["srocc"]:
            best = (m, g, v)
    return best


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


def too_close_threshold(y: np.ndarray, pred: np.ndarray, bin_width: float = 0.01, min_pairs: int = 300) -> dict:
    """Smallest predicted difference from which pairs are ordered correctly at least PAIR_ACCURACY of the time.

    Every pair of val videos (i, j): d = |pred_i - pred_j|; "correct" if the higher prediction belongs to
    the higher true score. Pairs are grouped by d in bins of 1 point (0.01); the threshold is the lower
    edge of the first bin from which EVERY later bin (with enough pairs) reaches the target accuracy.
    """
    i, j = np.triu_indices(len(y), k=1)
    d = np.abs(pred[i] - pred[j])
    keep = (d > 0) & (y[i] != y[j])
    i, j, d = i[keep], j[keep], d[keep]
    correct = np.sign(pred[i] - pred[j]) == np.sign(y[i] - y[j])
    bins = np.floor(d / bin_width).astype(int)
    table = pd.DataFrame({"bin": bins, "correct": correct}).groupby("bin")["correct"].agg(["mean", "size"])
    table = table[table["size"] >= min_pairs]
    ok = table["mean"] >= PAIR_ACCURACY
    # first bin after which no bin falls below the target
    bad = table.index[~ok]
    first_ok = (bad.max() + 1) if len(bad) else table.index.min()
    return {
        "threshold": float(first_ok * bin_width),
        "pairs": int(len(d)),
        "accuracy_all_pairs": float(correct.mean()),
        "accuracy_by_point": {int(b): round(float(r["mean"]), 3) for b, r in table.head(30).iterrows()},
    }


def nearest_train_cosine(parts) -> np.ndarray:
    """For each test video, the CLIP cosine of its most similar TRAIN video (exact, with NumPy: FAISS
    can't be loaded next to LightGBM on macOS, see virallens/__init__.py)."""

    def unit(df):
        v = df[[c for c in df.columns if c.startswith("clip_all_")]].to_numpy(np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    return (unit(parts["test"]) @ unit(parts["train"]).T).max(axis=1)


def run_fusion(parts) -> dict:
    """Row G in a child process (see models/fusion.py: PyTorch and LightGBM must not share a process).
    The child gets train/val through Parquet files in a temp folder and answers with result.json."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for s in ("train", "val"):
            parts[s].to_parquet(folder / f"{s}.parquet", index=False)
        (folder / "job.json").write_text(json.dumps({"handcrafted": HANDCRAFTED, "grid": FUSION_GRID}))
        subprocess.run([sys.executable, "-m", "virallens.models.fusion", str(folder)], check=True)
        return json.loads((folder / "result.json").read_text())


def git_hash() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT
        ).stdout.strip()
    except OSError:
        return "unknown"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    t0 = time.time()
    df, pcas, cols = load()
    parts = split(df)
    n = {s: len(p) for s, p in parts.items()}
    print("videos per split:", n, flush=True)
    y = {s: parts[s]["ECR"].to_numpy() for s in parts}

    # ---- Ablation on val -------------------------------------------------
    ablation: dict[str, dict] = {}
    ablation["A"] = {"label": "Always 0.5", "val": {"mae": float(np.mean(np.abs(y["val"] - 0.5)))}}
    # Val metrics with bootstrap intervals (on VAL: they show how much rows could differ by chance;
    # test is still touched only once, at the end).
    ablation["B"] = {
        "label": "Text only (title + description)",
        "val": evaluate_with_ci(y["val"], parts["val"]["text_score"].to_numpy()),
    }
    models, settings = {}, {}
    labels = {
        "C": "Hand-made video + audio",
        "D": "+ text score",
        "E": "+ CLIP (what it looks like)",
        "F": "+ Whisper (what is said)",
    }
    for key in ("C", "D", "E", "F"):
        m, g, _ = tune(parts, cols[key])
        v = evaluate_with_ci(y["val"], lgbm_predict(m, parts["val"][cols[key]]))
        models[key], settings[key] = m, g
        ablation[key] = {"label": labels[key], "val": v, "n_features": len(cols[key]), "settings": g,
                         "trees": m.best_iteration}  # fmt: skip
        print(f"{key} {labels[key]:30s} val SROCC {v['srocc']:.4f}  {g}  trees {m.best_iteration}", flush=True)

    fus = run_fusion(parts)
    ablation["G"] = {
        "label": "PyTorch fusion (all inputs)",
        "val": evaluate_with_ci(y["val"], np.array(fus["val_pred"])),
        "settings": fus["settings"],
        "tried": fus["tried"],
    }

    # ---- Choice (val only) -----------------------------------------------
    best_lgbm = max(("C", "D", "E", "F"), key=lambda k: ablation[k]["val"]["srocc"])
    best_overall = max(("B", "C", "D", "E", "F", "G"), key=lambda k: ablation[k]["val"]["srocc"])
    margin = ablation["G"]["val"]["srocc"] - ablation[best_lgbm]["val"]["srocc"]
    if best_overall == "G" and margin < CHOICE_MARGIN:
        choice, why = best_lgbm, f"PyTorch beat the best LightGBM by only {margin:+.4f} (< {CHOICE_MARGIN})"
    elif best_overall == "B":
        choice, why = best_lgbm, "text-only is best on val, but the app scores videos: best video model used"
    else:
        choice, why = best_overall, "best validation Spearman"
    if choice == "G":
        raise SystemExit("PyTorch won by >= 0.01: grouped KernelSHAP path needed (stop and decide, per the plan)")
    if choice == "F":
        # Whisper can't be served faithfully (parity test, 5 Dec): on ~38% of videos Whisper falls back to
        # RANDOM sampling, so the stored training transcripts can't be reproduced for an upload; and
        # mlx-whisper exists only on macOS, so a Linux server would see "no speech" for every upload.
        # Same rule as for PyTorch: a gain under CHOICE_MARGIN doesn't pay for that.
        gain = ablation["F"]["val"]["srocc"] - ablation["E"]["val"]["srocc"]
        if gain < CHOICE_MARGIN:
            choice = "E"
            why = (
                f"F (+ Whisper) beat E by only {gain:+.4f} (< {CHOICE_MARGIN}), and speech can't be computed "
                "the same way in the app (random Whisper fallback; no Whisper on Linux)"
            )
    print(f"choice: {choice} ({why})", flush=True)
    point, ccols = models[choice], cols[choice]

    # ---- 80% range -------------------------------------------------------
    q = {a: fit_lgbm(parts, ccols, settings[choice], {"objective": "quantile", "alpha": a, "metric": "quantile"})
         for a in (0.1, 0.9)}  # fmt: skip

    def raw_range(s):
        a, b = lgbm_predict(q[0.1], parts[s][ccols]), lgbm_predict(q[0.9], parts[s][ccols])
        return np.minimum(a, b), np.maximum(a, b)

    offset = conformal_offset(y["val"], *raw_range("val"))

    # ---- Too close to call (val pairs) ----------------------------------
    pred_val = lgbm_predict(point, parts["val"][ccols])
    close = too_close_threshold(y["val"], pred_val)
    print(f"too close to call below {close['threshold'] * 100:.0f} points", flush=True)

    # ---- TEST, once ------------------------------------------------------
    pred_test = lgbm_predict(point, parts["test"][ccols])
    test = {
        "chosen": evaluate_with_ci(y["test"], pred_test),
        "text_only": evaluate_with_ci(y["test"], parts["test"]["text_score"]),
        "handcrafted_only": evaluate_with_ci(y["test"], lgbm_predict(models["C"], parts["test"][cols["C"]])),
        "always_half_mae": float(np.mean(np.abs(y["test"] - 0.5))),
    }
    lo_t, hi_t = raw_range("test")
    range_raw = coverage_ci(y["test"], lo_t, hi_t)
    range_cal = coverage_ci(y["test"], np.clip(lo_t - offset, 0, 1), np.clip(hi_t + offset, 0, 1))
    near = nearest_train_cosine(parts)
    far = near < SAME_CREATOR_COSINE
    sensitivity = {
        "all": {"n": int(len(near)), "srocc": test["chosen"]["srocc"]},
        "far_from_train": {"n": int(far.sum()), **evaluate_with_ci(y["test"][far], pred_test[far])},
        "nearest_cosine_median": float(np.median(near)),
    }
    sensitivity["drop"] = sensitivity["all"]["srocc"] - sensitivity["far_from_train"]["srocc"]
    val_chosen = ablation[choice]["val"]["srocc"]
    print(
        f"TEST chosen {fmt(test['chosen'])} | text-only {fmt(test['text_only'])} | "
        f"handcrafted {fmt(test['handcrafted_only'])} | range {range_cal['coverage']:.3f} | "
        f"far-from-train n={far.sum()} SROCC {sensitivity['far_from_train']['srocc']:.3f}",
        flush=True,
    )
    alarms = []
    if test["chosen"]["srocc"] > 0.75:
        alarms.append("test Spearman above 0.75")
    if val_chosen - test["chosen"]["srocc"] > 0.08:
        alarms.append(f"val-to-test Spearman drop {val_chosen - test['chosen']['srocc']:.3f} > 0.08")

    # ---- Save ------------------------------------------------------------
    result = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "git": git_hash(),
        "n_videos": n,
        "ablation": ablation,
        "choice": choice,
        "choice_label": ablation[choice]["label"],
        "choice_name": FULL_NAMES[choice],  # shown in the app and on the website
        "choice_why": why,
        "columns": ccols,
        "settings": settings[choice],
        "test": test,
        "range": {"level": LEVEL, "offset": offset, "test_raw": range_raw, "test": range_cal},
        "too_close": close,
        "same_creator_check": sensitivity,
        "alarms": alarms,
        "seconds": round(time.time() - t0),
    }
    (RESULTS / "final.json").write_text(json.dumps(result, indent=2))
    df[["Id", "split", "ECR"] + ccols].to_parquet(MATRIX, index=False)
    pd.concat(
        [parts[s][["Id", "split"]].assign(pred=lgbm_predict(point, parts[s][ccols])) for s in ("val", "test")]
    ).to_parquet(OFFLINE_PREDS, index=False)
    write_tables(result)

    BUNDLE.mkdir(parents=True, exist_ok=True)
    point.save_model(str(BUNDLE / "lgbm_point.txt"), num_iteration=point.best_iteration)
    q[0.1].save_model(str(BUNDLE / "lgbm_q10.txt"), num_iteration=q[0.1].best_iteration)
    q[0.9].save_model(str(BUNDLE / "lgbm_q90.txt"), num_iteration=q[0.9].best_iteration)
    with open(BUNDLE / "pcas.pkl", "wb") as f:
        pickle.dump(pcas, f)
    for name in ("lgbm_text.txt", "tfidf.pkl"):  # the text model the app needs for "text_score"
        shutil.copy(TEXT_MODEL_DIR / name, BUNDLE / name)
    from virallens.serving.similar import app_index

    n_similar = app_index(BUNDLE)  # train-split videos only, stats only
    meta = {
        **{
            k: result[k]
            for k in ("created", "git", "choice", "choice_label", "choice_name", "columns", "settings", "n_videos")
        },
        "handcrafted": HANDCRAFTED,
        "uses_speech": any(c.startswith("speech_") or c == "has_speech" for c in ccols),
        "conformal_offset": offset,
        "level": LEVEL,
        "too_close_points": round(close["threshold"] * 100, 1),
        "metrics": {"val_srocc": val_chosen, "test": test["chosen"], "range_test": range_cal},
        "similar_videos": n_similar,
    }
    (BUNDLE / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"bundle -> {BUNDLE.relative_to(ROOT)} ({time.time() - t0:.0f}s)")
    if alarms:
        print("SUSPICIOUS:", alarms)


def write_tables(r: dict) -> None:
    ab, t = r["ablation"], r["test"]
    lines = [
        "# Phase E: which inputs predict a hook? (video subset)\n",
        f"Same videos for every row: {r['n_videos']['train']:,} train / {r['n_videos']['val']:,} val / "
        f"{r['n_videos']['test']:,} test (near-duplicate drops applied). Rows are compared on **validation**; "
        "test was scored once, at the end, for three models only.\n",
        "| Row | Inputs | Val Spearman | Val PLCC | Val MAE | Settings |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for k, a in ab.items():
        v = a["val"]
        cells = [f"{v[m]:.3f}" if m in v else "n/a" for m in ("srocc", "plcc", "mae")]
        bold = "**" if k == r["choice"] else ""
        lines.append(
            f"| {bold}{k}{bold} | {bold}{a['label']}{bold} | " + " | ".join(cells) + f" | {a.get('settings', '')} |"
        )
    lines += [
        "",
        f"**Chosen: {r['choice']} ({r['choice_label']})**: {r['choice_why']}.",
        "",
        "## Test (scored once)",
        "",
        "| Model | Spearman [95% CI] | PLCC [95% CI] | MAE [95% CI] |",
        "| --- | --- | --- | --- |",
        *[
            f"| {name} | {fmt(t[k])} | {fmt(t[k], 'plcc')} | {fmt(t[k], 'mae')} |"
            for k, name in (
                ("chosen", f"**Chosen ({r['choice']})**"),
                ("text_only", "Text only"),
                ("handcrafted_only", "Hand-made video + audio only"),
            )
        ],  # fmt: skip
        f"| Always 0.5 | n/a | n/a | {t['always_half_mae']:.3f} |",
        "",
        f"**80% range:** quantile models + conformal widening ({r['range']['offset']:+.3f}) on val. Test coverage "
        f"{r['range']['test_raw']['coverage']:.1%} before -> **{r['range']['test']['coverage']:.1%} "
        f"[{r['range']['test']['coverage_lo']:.1%}, {r['range']['test']['coverage_hi']:.1%}]** after; mean width "
        f"{r['range']['test']['mean_width']:.2f}.",
        "",
        f"**Too close to call:** below **{r['too_close']['threshold'] * 100:.0f} points** of predicted difference. "
        f"Method: all {r['too_close']['pairs']:,} pairs of val videos, grouped by predicted difference (1-point bins, "
        f"at least 300 pairs each); the threshold is where every larger bin orders pairs correctly at least "
        f"{PAIR_ACCURACY:.0%} of the time.",
        "",
        f"**Same-creator check:** test Spearman {r['same_creator_check']['all']['srocc']:.3f} on all "
        f"{r['same_creator_check']['all']['n']} test videos vs "
        f"{fmt(r['same_creator_check']['far_from_train'])} on the {r['same_creator_check']['far_from_train']['n']} "
        f"whose nearest train video has CLIP cosine < {SAME_CREATOR_COSINE} "
        f"(drop {r['same_creator_check']['drop']:+.3f}).",
    ]
    (RESULTS / "final_table.md").write_text("\n".join(lines) + "\n")
    exp = RESULTS / "experiments.md"
    text = exp.read_text() if exp.exists() else "# Experiments\n"
    marker = "\n<!-- phase-e -->\n"
    text = text.split(marker)[0].rstrip() + "\n" + marker + "\n" + "\n".join(lines) + "\n"
    exp.write_text(text)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
