"""Scoring: SROCC (main), PLCC and MAE, with bootstrap confidence intervals.

from virallens.models.evaluate import evaluate, evaluate_with_ci
evaluate(y_true, y_pred)          -> {"srocc": ..., "plcc": ..., "mae": ...}
evaluate_with_ci(y_true, y_pred)  -> the same, plus 95% intervals, e.g. "srocc_lo", "srocc_hi"
"""

from __future__ import annotations

import math

import numpy as np
from scipy.stats import pearsonr, rankdata


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    # A constant prediction (e.g. "always 0.5") has no spread, so correlation is undefined: NaN.
    if np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    return float(pearsonr(a, b)[0])


def evaluate(y_true, y_pred) -> dict[str, float]:
    """SROCC: does the model put videos in the right ORDER? (main metric; ECR is a rank)
    PLCC:  does it get the linear relationship right?
    MAE:   how far off is it on average, in ECR units?
    """
    y_true, y_pred = np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float)
    return {
        # Spearman = Pearson correlation of the ranks.
        "srocc": _pearson(rankdata(y_true), rankdata(y_pred)),
        "plcc": _pearson(y_true, y_pred),
        "mae": float(np.mean(np.abs(y_true - y_pred))),
    }


def evaluate_with_ci(y_true, y_pred, n_boot: int = 1000, seed: int = 42, level: float = 0.95) -> dict[str, float]:
    """Scores plus a bootstrap confidence interval for each.

    Bootstrap: draw len(y) rows WITH replacement, score them, repeat n_boot times.
    The middle 95% of those scores is the interval. A wide interval means the score
    could easily have been different with a slightly different test set.
    """
    y_true, y_pred = np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float)
    point = evaluate(y_true, y_pred)
    rng = np.random.default_rng(seed)
    n = len(y_true)
    samples = {k: [] for k in point}
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        for k, v in evaluate(y_true[idx], y_pred[idx]).items():
            samples[k].append(v)
    lo_q, hi_q = (1 - level) / 2 * 100, (1 + level) / 2 * 100
    out = dict(point)
    for k, vals in samples.items():
        vals = np.asarray(vals)
        vals = vals[~np.isnan(vals)]
        out[f"{k}_lo"] = float(np.percentile(vals, lo_q)) if len(vals) else float("nan")
        out[f"{k}_hi"] = float(np.percentile(vals, hi_q)) if len(vals) else float("nan")
    return out


def fmt(scores: dict[str, float], metric: str = "srocc") -> str:
    """'0.312 [0.29, 0.33]' or 'n/a' when undefined."""
    v = scores.get(metric, float("nan"))
    if np.isnan(v):
        return "n/a"
    lo, hi = scores.get(f"{metric}_lo"), scores.get(f"{metric}_hi")
    if lo is None or np.isnan(lo):
        return f"{v:.3f}"
    return f"{v:.3f} [{lo:.3f}, {hi:.3f}]"


# Lives here (not in models/final.py) so tests and the app can use it without the training stack (MLflow).
def conformal_offset(y: np.ndarray, lo: np.ndarray, hi: np.ndarray, level: float = 0.8) -> float:
    """How much to widen [lo, hi] so that `level` of these videos fall inside (split-conformal, CQR).

    For each video, the "miss" is how far the truth lies outside its range (negative when inside).
    The level-quantile of the misses is the widening needed. The (n + 1) correction makes the
    guarantee hold for a NEW video, not just for these ones.
    """
    miss = np.maximum(lo - y, y - hi)
    n = len(y)
    q = min(1.0, math.ceil((n + 1) * level) / n)
    return float(np.quantile(miss, q, method="higher"))
