"""Explain the best LightGBM model (SHAP) and add an 80% prediction range (quantile models).

Run (after train_lgbm):
    uv run python -m virallens.models.explain_lgbm

Writes
    results/shap_summary.png, results/shap_summary.md   which features move predictions most
    results/quantile_coverage.json                      how often the 80% range contains the true ECR
"""

from __future__ import annotations

import json
from dataclasses import fields
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files, no window
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from virallens.models.tracking import log_experiment  # noqa: E402
from virallens.models.train_lgbm import Config, Matrices, load_frame, train_one  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
BEST = RESULTS / "lgbm_best.json"
SHAP_ROWS = 3000  # SHAP on a sample of validation rows: enough for stable averages, quick to compute


def load_best_config() -> Config:
    raw = json.loads(BEST.read_text())["config"]
    return Config(**{f.name: raw[f.name] for f in fields(Config) if f.name in raw})


def family(name: str) -> str:
    if name.startswith("tfidf_"):
        return "TF-IDF words (all)"
    if name.startswith("txt_"):
        return "MiniLM text embedding (all 384)"
    return name


def shap_summary(model, X_val, names: list[str]) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    idx = rng.choice(X_val.shape[0], size=min(SHAP_ROWS, X_val.shape[0]), replace=False)
    # pred_contrib=True: LightGBM's built-in TreeSHAP. One column per feature + a last "bias" column.
    contrib = model.predict(X_val[idx], num_iteration=model.best_iteration, pred_contrib=True)
    contrib = contrib.toarray() if hasattr(contrib, "toarray") else np.asarray(contrib)
    mean_abs = np.abs(contrib[:, :-1]).mean(axis=0)
    per_feature = pd.DataFrame({"feature": names, "mean_abs_shap": mean_abs})
    per_feature["family"] = per_feature["feature"].map(family)
    return per_feature


def plot(per_feature: pd.DataFrame, path: Path) -> pd.DataFrame:
    fam = per_feature.groupby("family")["mean_abs_shap"].sum().sort_values()
    top = per_feature.sort_values("mean_abs_shap").tail(15)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), gridspec_kw={"width_ratios": [1, 1.3]})
    for ax, data, labels, title in (
        (axes[0], fam.to_numpy(), fam.index, "By feature group (sum of mean |SHAP|)"),
        (
            axes[1],
            top["mean_abs_shap"].to_numpy(),
            top["feature"].str.replace(r"^tfidf_\d+_", "word: ", regex=True),
            "Top 15 single features (mean |SHAP|)",
        ),
    ):
        ax.barh(labels, data, color="#257de0", height=0.6)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.set_xlabel("average size of effect on predicted ECR")
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="y", labelsize=8)
    plt.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return fam.sort_values(ascending=False)


def quantile_range(cfg: Config, m: Matrices) -> dict:
    """Two extra models predicting the 10th and 90th percentile of ECR for each video."""
    preds = {}
    for alpha in (0.1, 0.9):
        model, X, _ = train_one(cfg, m, params_override={"objective": "quantile", "alpha": alpha, "metric": "quantile"})
        preds[alpha] = {s: model.predict(X[s], num_iteration=model.best_iteration) for s in ("val", "test")}
    out = {}
    for split in ("val", "test"):
        y = m.y(split)
        # The two models are trained separately, so very rarely low > high: sort each pair.
        lo = np.clip(np.minimum(preds[0.1][split], preds[0.9][split]), 0, 1)
        hi = np.clip(np.maximum(preds[0.1][split], preds[0.9][split]), 0, 1)
        inside = (y >= lo) & (y <= hi)
        # Bootstrap interval for coverage, like every other test number.
        rng = np.random.default_rng(42)
        boots = [inside[rng.integers(0, len(y), len(y))].mean() for _ in range(1000)]
        out[split] = {
            "coverage": float(inside.mean()),
            "coverage_lo": float(np.percentile(boots, 2.5)),
            "coverage_hi": float(np.percentile(boots, 97.5)),
            "mean_width": float((hi - lo).mean()),
            "n": int(len(y)),
        }
    return out


def main() -> None:
    cfg = load_best_config()
    print("best config:", cfg.name)
    m = Matrices(load_frame())
    model, X, names = train_one(cfg, m)

    per_feature = shap_summary(model, X["val"], names)
    fam = plot(per_feature, RESULTS / "shap_summary.png")
    top = per_feature.sort_values("mean_abs_shap", ascending=False).head(20)
    with open(RESULTS / "shap_summary.md", "w") as f:
        f.write(
            f"# SHAP summary: {cfg.name}\n\nMean |SHAP| on {SHAP_ROWS:,} validation videos: the average size of a "
            "feature's push on the predicted ECR (up or down).\n\n![SHAP summary](shap_summary.png)\n\n"
            "## By feature group\n\n| Group | Sum of mean abs SHAP |\n| --- | --- |\n"
        )
        f.writelines(f"| {k} | {v:.4f} |\n" for k, v in fam.items())
        f.write("\n## Top 20 single features\n\n| Feature | Mean abs SHAP |\n| --- | --- |\n")
        f.writelines(f"| {r.feature} | {r.mean_abs_shap:.4f} |\n" for r in top.itertuples())
    print(fam.round(4).to_string())

    cov = quantile_range(cfg, m)
    (RESULTS / "quantile_coverage.json").write_text(json.dumps(cov, indent=2))
    t = cov["test"]
    print(
        f"80% range coverage: val {cov['val']['coverage']:.3f} | test {t['coverage']:.3f} "
        f"[{t['coverage_lo']:.3f}, {t['coverage_hi']:.3f}] | mean width {t['mean_width']:.3f}"
    )
    log_experiment(
        name=f"quantile 10/90 {cfg.name}",
        model="lightgbm quantile",
        feature_group="tabular+tfidf+minilm",
        val={"srocc": float("nan")},
        test=None,
        takeaway=f"80% range covers {t['coverage']:.1%} of test videos (target 80%), mean width {t['mean_width']:.2f}.",
        params={"alphas": "0.1,0.9", "config": cfg.name},
    )


if __name__ == "__main__":
    main()
