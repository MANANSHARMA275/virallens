"""Tests for the feature functions, scoring and splits.

Run:
    uv run pytest -q

The video tests generate a tiny synthetic video with ffmpeg (4 s, a cut at 2 s, a beep),
so they don't depend on the real dataset and run in a few seconds.
"""

from __future__ import annotations

import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest
from conftest import run_isolated

from virallens.features.audio import audio_features
from virallens.features.text import combined_text
from virallens.features.video import motion, video_features
from virallens.models.evaluate import evaluate, evaluate_with_ci
from virallens.models.splits import make_splits

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


@pytest.fixture(scope="module")
def tiny_video(tmp_path_factory):
    """4-second vertical video: 2 s black then 2 s white (a hard cut at 2 s), with a 440 Hz tone."""
    path = tmp_path_factory.mktemp("vid") / "tiny.mp4"
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=180x320:d=2:r=30",
        "-f",
        "lavfi",
        "-i",
        "color=c=white:s=180x320:d=2:r=30",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=4",
        "-filter_complex",
        "[0:v][1:v]concat=n=2:v=1:a=0[v]",
        "-map",
        "[v]",
        "-map",
        "2:a",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(path),
    ]
    subprocess.run(cmd, check=True)
    return path


@pytest.fixture(scope="module")
def silent_video(tmp_path_factory):
    """2-second video with no audio track at all."""
    path = tmp_path_factory.mktemp("vid") / "silent.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=gray:s=180x320:d=2:r=30",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
    )
    return path


# --- video features ------------------------------------------------------------------------
@needs_ffmpeg
def test_video_features_on_tiny_video(tiny_video):
    f = video_features(tiny_video)
    assert f["duration_s"] == pytest.approx(4.0, abs=0.2)
    assert f["is_vertical"] == 1  # 180 wide x 320 tall
    assert f["cuts"] == 1  # black -> white
    assert f["seconds_to_first_cut"] == pytest.approx(2.0, abs=0.2)
    assert f["cuts_first3s"] == 1
    assert f["brightness_first3s"] < f["brightness"]  # the hook is mostly black, the end white


def test_motion_is_zero_for_still_frames_and_positive_for_change():
    still = np.full((5, 10, 10), 100, dtype=np.uint8)
    moving = np.stack([np.full((10, 10), v, dtype=np.uint8) for v in (0, 255, 0, 255)])
    assert motion(still) == 0.0
    assert motion(moving) == pytest.approx(1.0)
    assert motion(still[:1]) == 0.0  # one frame: nothing to compare


# --- audio features ------------------------------------------------------------------------
@needs_ffmpeg
def test_audio_features_on_tone(tiny_video):
    a = audio_features(tiny_video)
    assert a["has_audio"] == 1
    assert a["silence_share"] < 0.1  # a constant tone is never silent
    assert abs(a["loudness_jump_db"]) < 3  # same loudness in the hook and the rest


@needs_ffmpeg
def test_audio_features_without_audio_track(silent_video):
    a = audio_features(silent_video)
    assert a["has_audio"] == 0
    assert np.isnan(a["loudness_db_first3s"])


# --- text --------------------------------------------------------------------------------
def test_combined_text_handles_missing_parts():
    t = combined_text(pd.Series(["Hi", None, None, "  "]), pd.Series(["there", "only desc", None, None]))
    assert t.tolist() == ["Hi. there", "only desc", "", ""]


# --- evaluate ----------------------------------------------------------------------------------
def test_evaluate_perfect_reversed_and_constant():
    y = np.linspace(0, 1, 50)
    assert evaluate(y, y)["srocc"] == pytest.approx(1.0)
    assert evaluate(y, y)["mae"] == pytest.approx(0.0)
    assert evaluate(y, 1 - y)["srocc"] == pytest.approx(-1.0)
    assert np.isnan(evaluate(y, np.full_like(y, 0.5))["srocc"])  # no ranking -> undefined


def test_bootstrap_interval_contains_point_estimate():
    rng = np.random.default_rng(0)
    y = rng.uniform(size=500)
    pred = y + rng.normal(0, 0.3, size=500)
    s = evaluate_with_ci(y, pred, n_boot=200)
    assert s["srocc_lo"] <= s["srocc"] <= s["srocc_hi"]
    assert s["srocc_hi"] - s["srocc_lo"] < 0.2


# --- splits ------------------------------------------------------------------------------
def _fake_ids(n=5000):
    rng = np.random.default_rng(1)
    return pd.DataFrame(
        {"Id": [f"{i:032x}" for i in rng.integers(0, 2**62, n)], "ecr_decile": np.repeat(np.arange(10), n // 10)}
    )


def test_splits_have_no_overlap_and_right_sizes():
    df = _fake_ids()
    s = make_splits(df)
    groups = {k: set(v) for k, v in s.groupby("split")["Id"]}
    assert not (groups["train"] & groups["val"]) and not (groups["train"] & groups["test"])
    assert not (groups["val"] & groups["test"])
    assert len(s) == len(df)
    shares = s["split"].value_counts(normalize=True)
    assert shares["train"] == pytest.approx(0.70, abs=0.01)
    assert shares["val"] == pytest.approx(0.15, abs=0.01)


def test_splits_are_stratified_and_reproducible():
    df = _fake_ids()
    a, b = make_splits(df), make_splits(df)
    assert a.equals(b)  # same input, same split
    per = a.merge(df, on="Id").groupby(["ecr_decile", "split"]).size().unstack()
    assert (per["train"] / per.sum(axis=1)).between(0.69, 0.71).all()


def test_splits_do_not_depend_on_row_order():
    df = _fake_ids()
    shuffled = df.sample(frac=1, random_state=3)
    assert make_splits(df).equals(make_splits(shuffled))  # the hash, not the row position, decides


# ---------------------------------------------------------------------------
# Near-duplicates and similar-video search (synthetic unit vectors, no real data)
# ---------------------------------------------------------------------------
def test_near_duplicate_pairs_finds_only_close_pairs():
    # FAISS inside: runs in its own process (see conftest.run_isolated)
    run_isolated("""
        import numpy as np
        from virallens.models.dedup import near_duplicate_pairs
        # a and b point almost the same way (a repost); c points elsewhere.
        v = np.array([[1, 0, 0], [1, 0.05, 0], [0, 1, 0]], dtype=np.float32)
        v = np.ascontiguousarray(v / np.linalg.norm(v, axis=1, keepdims=True))
        pairs = near_duplicate_pairs(["a", "b", "c"], v, threshold=0.97)
        assert list(zip(pairs["a"], pairs["b"])) == [("a", "b")]  # each pair once, never a video with itself
        assert pairs["cosine"].iloc[0] > 0.99
    """)


def test_groups_link_chains_into_one_group():
    from virallens.models.dedup import groups

    # A~B and B~C should put A, B and C in one group even though A and C were never compared directly.
    pairs = pd.DataFrame({"a": ["A", "B", "X"], "b": ["B", "C", "Y"], "cosine": [0.98] * 3})
    g = groups(pairs)
    assert g["A"] == g["B"] == g["C"]
    assert g["X"] == g["Y"] != g["A"]


def _labelled(rows):
    from virallens.models.dedup import label_pairs

    pairs = pd.DataFrame(rows, columns=["a", "b", "cosine"])
    splits = pd.Series({"T1": "train", "T2": "train", "V1": "val", "V2": "val", "S1": "test", "S2": "test"})
    return label_pairs(pairs, splits)


def test_eval_drops_takes_the_val_or_test_member():
    from virallens.models.dedup import eval_drops

    pairs = _labelled([("V1", "T1", 0.98), ("T2", "S1", 0.99), ("S2", "V2", 0.98), ("T1", "T2", 0.99)])
    drops = eval_drops(pairs).set_index("Id")
    # train-val -> the val member; train-test -> the test member; val-test -> the test member;
    # train-train -> nothing (no leak into evaluation).
    assert drops["split"].to_dict() == {"V1": "val", "S1": "test", "S2": "test"}
    assert drops.loc["S2", "kind"] == "val-test"


def test_stop_rule_triggers_above_one_percent():
    from virallens.models.dedup import stop_check

    pairs = _labelled([("V1", "T1", 0.98), ("S1", "T2", 0.98)])
    ok = stop_check(pairs, {"train": 1000, "val": 200, "test": 200})  # 1 pair vs limit 2.0
    assert not ok["val"]["stop"] and not ok["test"]["stop"]
    stop = stop_check(pairs, {"train": 1000, "val": 50, "test": 200})  # 1 pair vs limit 0.5
    assert stop["val"]["stop"] and not stop["test"]["stop"]


def test_load_splits_leaves_out_the_drops_and_needs_the_file(tmp_path, monkeypatch):
    from virallens.models import splits as sp

    pd.DataFrame({"Id": ["a", "b", "c"], "split": ["train", "val", "test"]}).to_parquet(tmp_path / "s.parquet")
    monkeypatch.setattr(sp, "SPLITS", tmp_path / "s.parquet")
    monkeypatch.setattr(sp, "NEAR_DUP_DROPS", tmp_path / "drops.csv")
    with pytest.raises(FileNotFoundError):  # never silently unfiltered
        sp.load_splits()
    pd.DataFrame({"Id": ["c"], "split": ["test"]}).to_csv(tmp_path / "drops.csv", index=False)
    assert sp.load_splits()["Id"].tolist() == ["a", "b"]
    assert len(sp.load_splits(drop_near_duplicates=False)) == 3


def test_similar_excludes_the_query_and_sorts_by_similarity():
    # The research index uses FAISS: runs in its own process (see conftest.run_isolated)
    run_isolated("""
        import numpy as np
        from virallens.serving import similar as sim
        ids = ["q", "near", "mid", "far"]
        v = np.array([[1, 0], [0.99, 0.1], [0.7, 0.7], [0, 1]], dtype=np.float32)
        v = np.ascontiguousarray(v / np.linalg.norm(v, axis=1, keepdims=True))
        index = sim.build_index(ids, v)
        # Use the in-memory index instead of reading files from data/index/.
        sim._loaded = lambda: (index, ids, {x: i for i, x in enumerate(ids)})
        result = sim.similar("q", k=2)
        assert [vid for vid, _ in result] == ["near", "mid"] and result[0][1] > result[1][1]
        try:
            sim.similar("not-a-video")
            raise SystemExit("expected KeyError")
        except KeyError:
            pass
    """)


def test_app_and_training_never_load_faiss():
    """The app (pipeline, API, worker) and the model scripts must never hold FAISS next to LightGBM."""
    run_isolated("""
        import importlib.util, sys
        import virallens.serving.api, virallens.serving.worker, virallens.serving.pipeline
        # The training scripts need the research stack (MLflow); CI installs only the serving packages.
        if importlib.util.find_spec("mlflow"):
            import virallens.models.final, virallens.models.text_model
        assert "faiss" not in sys.modules, "faiss loaded next to LightGBM"
    """)


def test_app_similar_index_is_train_only_and_stats_only():
    """The app's look-alikes: train-split videos only, and no Id or other identifying column."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    stats_file, vec_file = root / "models/serving/similar_stats.parquet", root / "models/serving/similar_vectors.npy"
    if not (stats_file.exists() and vec_file.exists()):
        pytest.skip("app bundle not built (needs the private data)")
    from virallens.models.splits import load_splits

    stats = pd.read_parquet(stats_file)
    assert list(stats.columns) == ["hook_score", "hook_decile", "duration_s", "cuts_first3s", "has_audio"]
    embedded = set(pd.read_parquet(root / "data/features/embeddings.parquet", columns=["Id"])["Id"])
    n_train_videos = len(set(load_splits().query("split == 'train'")["Id"]) & embedded)
    assert np.load(vec_file).shape == (len(stats), 512) and len(stats) == n_train_videos


def test_fusion_module_never_loads_lightgbm():
    """PyTorch and LightGBM must not share a process on macOS (two OpenMP copies: hang or crash)."""
    import subprocess
    import sys

    code = "import sys, virallens.models.fusion; assert 'lightgbm' not in sys.modules"
    subprocess.run([sys.executable, "-c", code], check=True, timeout=120)
