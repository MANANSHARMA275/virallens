"""Analyse one video: the same feature code as training, the chosen model, plain-word reasons.

    from virallens.serving.pipeline import analyze_video
    result = analyze_video("my_video.mp4", title="...", description="...")

Returns a dict (see `analyze_video`): the hook percentile, the 80% range, the top 5 reasons and
5 similar videos as stats only.

No training-serving skew: every feature is computed by the SAME functions that built the training
tables (virallens.features.*, virallens.data.ingest.clean, the PCAs fitted in training). Nothing is
re-implemented here; tests/test_serving_skew.py checks one known video end to end.

Models load once per process (functools.lru_cache), so a Celery worker pays the load cost only once.
Where the model files live: $VIRALLENS_MODEL_DIR, default models/serving (written by models/final.py).
"""

from __future__ import annotations

import json
import os
import pickle
import tempfile
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from virallens.data.ingest import SCHEMA, clean
from virallens.features import embeddings as emb
from virallens.features.audio import audio_features
from virallens.features.pca import apply_pcas
from virallens.features.tabular import SERVING_FEATURES
from virallens.features.tabular import build as build_tabular
from virallens.features.text import combined_text, embed
from virallens.features.text import load_model as load_minilm
from virallens.features.video import video_features
from virallens.serving.normalize import normalize

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = Path(os.environ.get("VIRALLENS_MODEL_DIR", ROOT / "models" / "serving"))
N_REASONS, N_SIMILAR = 5, 5

DISCLAIMER = (
    "Trained on Snapchat Spotlight short videos (SnapUGC). A research demo, not a guarantee. "
    "It does not give separate scores for Instagram, TikTok or YouTube."
)


# ---------------------------------------------------------------------------
# Loading (once per process)
# ---------------------------------------------------------------------------
@dataclass
class Bundle:
    meta: dict
    point: object  # lightgbm.Booster for the predicted hook
    q10: object  # ... for the 10th percentile
    q90: object  # ... for the 90th percentile
    pcas: dict
    vectors: np.ndarray  # unit-length CLIP vectors of the TRAIN-split videos (look-alike search)
    stats: pd.DataFrame  # one row per indexed video: hook score, decile, duration, cuts, audio (no Ids)
    text_model: object  # lightgbm.Booster: the text-only model, whose score is one input of the video model
    tfidf: object  # the TF-IDF vectorizer fitted on train text (for the text model)
    benchmarks: dict  # typical values of strong (top 30%) train hooks, for specific tips; {} if missing


@lru_cache(maxsize=1)
def load_bundle(model_dir: str | None = None) -> Bundle:
    import lightgbm as lgb

    d = Path(model_dir) if model_dir else MODEL_DIR
    if not (d / "meta.json").exists():
        raise FileNotFoundError(f"no model bundle in {d}: run `uv run python -m virallens.models.final` first")
    meta = json.loads((d / "meta.json").read_text())
    if meta.get("uses_speech"):
        # Fail loudly instead of silently feeding zeros: this app no longer computes speech features.
        raise ValueError(f"the bundle in {d} needs speech (Whisper) features, which the app doesn't compute")
    with open(d / "pcas.pkl", "rb") as f:
        pcas = pickle.load(f)
    return Bundle(
        meta=meta,
        point=lgb.Booster(model_file=str(d / "lgbm_point.txt")),
        q10=lgb.Booster(model_file=str(d / "lgbm_q10.txt")),
        q90=lgb.Booster(model_file=str(d / "lgbm_q90.txt")),
        pcas=pcas,
        vectors=np.load(d / "similar_vectors.npy"),
        stats=pd.read_parquet(d / "similar_stats.parquet"),
        text_model=lgb.Booster(model_file=str(d / "lgbm_text.txt")),
        tfidf=_load_pickle(d / "tfidf.pkl"),
        # Optional: older bundles don't have it; tips then fall back to the general wording.
        benchmarks=json.loads(b.read_text()) if (b := d / "hook_benchmarks.json").exists() else {},
    )


def _load_pickle(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


@lru_cache(maxsize=1)
def clip_model():
    return emb.load_clip()


@lru_cache(maxsize=1)
def minilm():
    return load_minilm()


def warm_up() -> None:
    """Load every model now (a worker calls this at start, so the first user doesn't wait for it)."""
    load_bundle()
    clip_model()
    minilm()


# ---------------------------------------------------------------------------
# Features: the training code, applied to one file
# ---------------------------------------------------------------------------
def text_table(title: str | None, description: str | None) -> pd.DataFrame:
    """One-row table shaped like a raw CSV row, cleaned by the SAME ingest.clean() as training.

    In SnapUGC every '#' was replaced by a space ("#beach #diving" -> " beach  diving"), and the hashtag
    counter looks for exactly that pattern. So we do the same to the user's text before cleaning.
    """

    def as_dataset(t):
        return None if t is None else t.replace("#", " ")

    raw = pd.DataFrame(
        {
            "Id": ["upload"],
            "Title": [as_dataset(title)],
            "Description": [as_dataset(description)],
            "Download_link": [None],
        }
    ).astype({c: SCHEMA[c] for c in ("Id", "Title", "Description", "Download_link")})
    return clean(raw)


def extract_features(path: str | Path, title: str | None = None, description: str | None = None) -> dict:
    """Every raw feature for one video, computed exactly as in training. Raises if the video can't be read."""
    path = Path(path)
    hand = {**video_features(path), **audio_features(path)}

    frames = emb.video_frames(path)
    if isinstance(frames, Exception):
        raise frames
    model, proc, dev = clip_model()
    clip_all, clip_hook = emb.clip_vectors(frames, 1, model, proc, dev)

    cleaned = text_table(title, description)
    # Only the features an upload can have (not the link-domain flag: an upload has no link).
    tab = {k: v.item() for k, v in build_tabular(cleaned).iloc[0][SERVING_FEATURES].items()}
    text = combined_text(cleaned["Title"], cleaned["Description"]).tolist()
    txt = embed(text, model=minilm())[0]
    # No Whisper: the served model (E) doesn't use speech. Whisper transcripts couldn't be reproduced for
    # uploads (random fallback) and mlx-whisper is macOS-only; see DECISIONS.md (5 Dec).
    return {
        "handcrafted": hand,
        "tabular": tab,
        "text": text[0],  # used only to compute text_score below; never returned or stored
        "txt": txt,
        "clip_all": clip_all[0],
        "clip_hook": clip_hook[0],
    }


def text_score(feats: dict, bundle: Bundle) -> float:
    """The text model's prediction for this title + description: built with the same features_matrix()
    as training rows (tabular + TF-IDF + MiniLM), from the same fitted TF-IDF."""
    from virallens.features.tabular import FEATURES
    from virallens.features.text import features_matrix  # NOT models.*: training code isn't on the server

    tab = np.array([[feats["tabular"][k] for k in FEATURES]], dtype=np.float32)
    X = features_matrix(tab, [feats["text"]], feats["txt"].reshape(1, -1), bundle.tfidf)
    return float(np.clip(bundle.text_model.predict(X)[0], 0, 1))


def model_row(feats: dict, bundle: Bundle) -> pd.DataFrame:
    """Raw features -> the one-row table the LightGBM models were trained on (PCAs applied)."""
    raw = {
        **{k: feats["handcrafted"].get(k, np.nan) for k in bundle.meta["handcrafted"]},
        "text_score": text_score(feats, bundle),
    }
    raw.update({f"clip_all_{i}": float(v) for i, v in enumerate(feats["clip_all"])})
    df = pd.DataFrame([raw])
    # Only the PCAs the model uses (the bundle also holds the speech PCA from the ablation; unused).
    used = [n for n in bundle.pcas if any(c.startswith(f"{n}_pc") for c in bundle.meta["columns"])]
    out = pd.concat([df] + apply_pcas(df, bundle.pcas, used), axis=1)
    return out[bundle.meta["columns"]].astype(float)


# ---------------------------------------------------------------------------
# Plain-word reasons
# ---------------------------------------------------------------------------
# feature -> (label, how to show its value). PCA parts of one embedding are summed into one reason.
GROUPS = {
    "clip_pc": "Visual content (what the video looks like)",
}
LABELS = {
    "has_title": ("Having a title", lambda v: "yes" if v else "no"),
    "has_description": ("Having a description", lambda v: "yes" if v else "no"),
    "title_length": ("Title length", lambda v: f"{v:.0f} characters"),
    "description_length": ("Description length", lambda v: f"{v:.0f} characters"),
    "title_word_count": ("Words in the title", lambda v: f"{v:.0f}"),
    "hashtag_count": ("Hashtags", lambda v: f"{v:.0f}"),
    "duration_s": ("Video length", lambda v: f"{v:.1f} s"),
    "is_vertical": ("Vertical format", lambda v: "yes" if v else "no"),
    "cuts": ("Number of cuts", lambda v: f"{v:.0f}"),
    "cuts_per_min": ("Editing pace", lambda v: f"{v:.0f} cuts per minute"),
    "cuts_first3s": ("Cuts in the first 3 seconds", lambda v: f"{v:.0f}"),
    "seconds_to_first_cut": ("Time to the first cut", lambda v: f"{v:.1f} s"),
    "motion": ("Movement on screen", lambda v: f"{v:.3f} (0 = still)"),
    "motion_first3s": ("Movement in the first 3 seconds", lambda v: f"{v:.3f} (0 = still)"),
    "brightness_first3s": ("Brightness in the first 3 seconds", lambda v: f"{v:.0%}"),
    "brightness": ("Brightness overall", lambda v: f"{v:.0%}"),
    "contrast_first3s": ("Contrast in the first 3 seconds", lambda v: f"{v:.2f}"),
    "has_audio": ("Has sound", lambda v: "yes" if v else "no"),
    "loudness_db_first3s": ("Loudness in the first 3 seconds", lambda v: f"{v:.0f} dB"),
    "loudness_db_rest": ("Loudness after the first 3 seconds", lambda v: f"{v:.0f} dB"),
    "loudness_jump_db": ("Loudness of the start vs the rest", lambda v: f"{v:+.0f} dB"),
    "silence_share": ("Share of silence", lambda v: f"{v:.0%}"),
    "silence_share_first3s": ("Silence in the first 3 seconds", lambda v: f"{v:.0%}"),
    "tempo_bpm": ("Music tempo", lambda v: f"{v:.0f} BPM"),
    "text_score": ("Your title and description", lambda v: f"{v * 100:.0f}/100 on their own"),
}


def reason_key(feature: str) -> str:
    """Which reason a model column counts towards: PCA parts of one embedding are one reason."""
    return next((g for g in GROUPS if feature.startswith(g)), feature)


def contributions(row: pd.DataFrame, bundle: Bundle) -> dict[str, float]:
    """SHAP value per reason (in ECR units), PCA parts summed. LightGBM computes TreeSHAP itself."""
    contrib = bundle.point.predict(row, pred_contrib=True)[0][:-1]  # last column = the average prediction
    out: dict[str, float] = {}
    for feature, c in zip(row.columns, contrib, strict=True):
        key = reason_key(feature)
        out[key] = out.get(key, 0.0) + float(c)
    return out


def describe(key: str, value, effect: float, benchmarks: dict | None = None) -> dict:
    points = effect * 100  # ECR 0..1 -> percentile points
    missing = value is None or (isinstance(value, float) and np.isnan(value))
    fmt = None
    if key in GROUPS:
        label, shown = GROUPS[key], None
    else:
        label, fmt = LABELS.get(key, (key, lambda v: f"{v}"))
        shown = "unknown" if missing else fmt(value)
    verb = "raises" if points > 0 else "lowers"
    text = f"{label}{f' ({shown})' if shown else ''} {verb} the predicted hook by about {abs(points):.1f} points."
    out = {
        "feature": key,
        "label": label,
        "value": shown,
        "effect_points": round(points, 1),
        "direction": "up" if points > 0 else "down",
        "text": text,
    }
    # What strong hooks (top 30% of TRAIN videos) tend to have, only where strong and weak hooks really
    # differ (see serving/benchmarks.py). Used by the tips; correlation, not cause.
    b = (benchmarks or {}).get(key)
    if b and b.get("meaningful") and not missing and fmt is not None:
        raw = float(value)
        if b["kind"] == "share_at_least_1":
            on_weak_side = (raw < 1) == b["higher_is_better"]
            strong, weak = f"{b['strong']:.0%}", f"{b['weak']:.0%}"
        else:
            on_weak_side = (raw < b["strong"]) == b["higher_is_better"]
            strong, weak = fmt(b["strong"]), fmt(b["weak"])
        out["benchmark"] = {"kind": b["kind"], "strong": strong, "weak": weak, "on_weak_side": on_weak_side}
    return out


def top_reasons(
    contrib: dict[str, float], row: pd.DataFrame, n: int = N_REASONS, benchmarks: dict | None = None
) -> list[dict]:
    keys = sorted(contrib, key=lambda k: abs(contrib[k]), reverse=True)[:n]
    return [describe(k, None if k in GROUPS else row[k].iloc[0], contrib[k], benchmarks) for k in keys]


# ---------------------------------------------------------------------------
# Similar videos (stats only)
# ---------------------------------------------------------------------------
def similar_videos(clip_all: np.ndarray, bundle: Bundle, k: int = N_SIMILAR) -> list[dict]:
    q = (clip_all / np.linalg.norm(clip_all)).astype(np.float32).reshape(1, -1)
    # Exact search: cosine with every train video (vectors are length 1), best k. Same maths as FAISS
    # IndexFlatIP, without loading FAISS next to LightGBM (macOS OpenMP clash; see virallens/__init__.py).
    sims = (bundle.vectors @ q.T)[:, 0]
    hits = np.argsort(-sims)[:k].reshape(1, -1)
    scores = sims[hits]
    return [
        {
            "similarity": round(float(s), 3),
            **{c: (v.item() if hasattr(v, "item") else v) for c, v in bundle.stats.iloc[int(h)].items()},
        }
        for s, h in zip(scores[0], hits[0], strict=True)
        if h >= 0
    ]


# ---------------------------------------------------------------------------
# The one function the app calls
# ---------------------------------------------------------------------------
def predict(row: pd.DataFrame, bundle: Bundle) -> tuple[float, float, float]:
    point = float(np.clip(bundle.point.predict(row)[0], 0, 1))
    a, b = float(bundle.q10.predict(row)[0]), float(bundle.q90.predict(row)[0])
    off = bundle.meta["conformal_offset"]  # widening measured on the validation set
    lo, hi = float(np.clip(min(a, b) - off, 0, 1)), float(np.clip(max(a, b) + off, 0, 1))
    return point, min(lo, point), max(hi, point)  # the range always contains the prediction


def warnings_for(hand: dict) -> list[str]:
    """Honest notes when an upload is outside what the model learned from."""
    w = []
    if not hand.get("has_audio"):
        w.append(
            "This video has no sound. Every training video had sound, so the model has never learned from a "
            "silent video: treat this score with extra caution."
        )
    return w


def analyze_video(path: str | Path, title: str | None = None, description: str | None = None) -> dict:
    """Hook percentile, 80% range, top reasons and similar-video stats for one video file."""
    t0 = time.time()
    bundle = load_bundle()
    with tempfile.TemporaryDirectory() as tmp:
        # Training-format copy first (480 px wide, <=60 fps, H.264/AAC); deleted with the temp folder.
        video = normalize(path, tmp)
        feats = extract_features(video, title, description)
    row = model_row(feats, bundle)
    point, lo, hi = predict(row, bundle)
    contrib = contributions(row, bundle)
    h = feats["handcrafted"]

    def num(v, nd=1):
        return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), nd)

    test = bundle.meta["metrics"]["test"]
    return {
        "hook_percentile": round(point * 100),
        "headline": f"Your hook is better than about {round(point * 100)}% of short videos in our dataset.",
        "range": {"low": round(lo * 100), "high": round(hi * 100), "level": round(bundle.meta["level"] * 100)},
        "reasons": top_reasons(contrib, row, benchmarks=bundle.benchmarks),
        "similar": similar_videos(feats["clip_all"], bundle),
        "video": {
            "duration_s": num(h["duration_s"]),
            "has_audio": int(h["has_audio"]),
            "cuts_first3s": int(h["cuts_first3s"]),
            "seconds_to_first_cut": num(h["seconds_to_first_cut"]),
            "loudness_db_first3s": num(h["loudness_db_first3s"], 0),
            "silence_share_first3s": num(h["silence_share_first3s"], 2),
            "is_vertical": int(h["is_vertical"]),
            "has_title": int(feats["tabular"]["has_title"]),
            "has_description": int(feats["tabular"]["has_description"]),
        },
        "model": {
            "name": bundle.meta["choice_name"],
            "test_srocc": round(test["srocc"], 3),
            "test_srocc_ci": [round(test["srocc_lo"], 3), round(test["srocc_hi"], 3)],
            "range_coverage": round(bundle.meta["metrics"]["range_test"]["coverage"], 3),
        },
        "warnings": warnings_for(h),
        "disclaimer": DISCLAIMER,
        "seconds": round(time.time() - t0, 1),
        # Internal fields (the API strips every key starting with "_"):
        "_contrib": contrib,
        "_point": point,  # unrounded prediction, for the robustness test
        "_too_close_points": bundle.meta["too_close_points"],  # used by compare_results()
    }


# ---------------------------------------------------------------------------
# Compare two edits
# ---------------------------------------------------------------------------
DEFAULT_TOO_CLOSE_POINTS = 5.0  # only used if a result lacks the bundle's measured threshold (e.g. old bundles)


def range_overlap(a: dict, b: dict) -> float:
    """Intersection over union of two ranges: 1 = identical, 0 = no overlap."""
    inter = max(0, min(a["high"], b["high"]) - max(a["low"], b["low"]))
    union = max(a["high"], b["high"]) - min(a["low"], b["low"])
    return inter / union if union else 1.0


def compare_results(a: dict, b: dict) -> dict:
    """Which edit's hook is predicted stronger, and why; honest when the ranges overlap a lot."""
    overlap = range_overlap(a["range"], b["range"])
    diff = a["hook_percentile"] - b["hook_percentile"]
    # Below this predicted difference, val pairs were ordered correctly less than 65% of the time
    # (measured in models/final.py); the range overlap is reported but no longer decides.
    threshold = a.get("_too_close_points", DEFAULT_TOO_CLOSE_POINTS)
    too_close = abs(diff) < threshold
    winner = None if too_close else ("a" if diff > 0 else "b")
    # Why: the reasons whose push differs most between the two edits, in the winner's favour.
    ca, cb = a.get("_contrib", {}), b.get("_contrib", {})
    sign = 1 if diff >= 0 else -1
    gaps = {k: sign * (ca.get(k, 0) - cb.get(k, 0)) * 100 for k in set(ca) | set(cb)}
    why = []
    for k in sorted(gaps, key=gaps.get, reverse=True)[:3]:
        if gaps[k] <= 0.05:
            break
        label = GROUPS.get(k) or LABELS.get(k, (k,))[0]
        why.append(f"{label}: about {gaps[k]:.1f} points in favour of edit {'A' if sign > 0 else 'B'}.")
    if too_close:
        verdict = (
            f"Too close to call: edit A scores {a['hook_percentile']} and edit B {b['hook_percentile']}. "
            f"Differences under {threshold:.0f} points are ordered correctly less than 65% of the time."
        )
    else:
        w = "A" if winner == "a" else "B"
        verdict = (
            f"Edit {w} has the stronger predicted hook ({max(a['hook_percentile'], b['hook_percentile'])} vs "
            f"{min(a['hook_percentile'], b['hook_percentile'])}); the ranges overlap by {overlap:.0%}."
        )
    return {
        "winner": winner,
        "too_close": too_close,
        "difference_points": abs(diff),
        "range_overlap": round(overlap, 2),
        "threshold_points": threshold,
        "verdict": verdict,
        "why": why,
    }


def public(result: dict) -> dict:
    """Drop internal fields (those starting with '_') before a result leaves the worker."""
    return {k: v for k, v in result.items() if not k.startswith("_")}
