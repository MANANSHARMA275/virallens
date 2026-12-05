"""API tests: FastAPI's TestClient + Celery in eager mode (tasks run inline, no Redis).

The real model is swapped for a fake `analyze_video`, so these tests check the plumbing (validation,
jobs table, task flow, file clean-up, response shapes) in seconds. The real model is covered by the
slow test in test_serving_skew.py.
"""

from __future__ import annotations

import dataclasses

import pytest
from conftest import needs_ffmpeg
from fastapi.testclient import TestClient

from virallens.serving import pipeline, uploads
from virallens.serving.api import app
from virallens.serving.settings import settings

client = TestClient(app)


def fake_result(percentile: int, low: int, high: int, contrib: dict | None = None) -> dict:
    """A result with the same shape as pipeline.analyze_video returns."""
    return {
        "hook_percentile": percentile,
        "headline": f"Your hook is better than about {percentile}% of short videos in our dataset.",
        "range": {"low": low, "high": high, "level": 80},
        "reasons": [
            {
                "feature": "cuts_first3s",
                "label": "Cuts in the first 3 seconds",
                "value": "2",
                "effect_points": 3.1,
                "direction": "up",
                "text": "Cuts in the first 3 seconds (2) raises the predicted hook by about 3.1 points.",
            }
        ],
        "similar": [
            {
                "similarity": 0.91,
                "hook_score": 66,
                "hook_decile": 7,
                "duration_s": 9.5,
                "cuts_first3s": 1,
                "has_audio": 1,
            }
        ],
        "video": {
            "duration_s": 6.0,
            "has_audio": 1,
            "cuts_first3s": 2,
            "seconds_to_first_cut": 1.2,
            "loudness_db_first3s": -20.0,
            "silence_share_first3s": 0.0,
            "is_vertical": 1,
            "has_title": 0,
            "has_description": 0,
        },
        "model": {"name": "LightGBM (test)", "test_srocc": 0.3, "test_srocc_ci": [0.2, 0.4], "range_coverage": 0.8},
        "disclaimer": pipeline.DISCLAIMER,
        "seconds": 0.1,
        "_contrib": contrib or {"cuts_first3s": 0.031},
    }


@pytest.fixture
def fake_model(monkeypatch):
    """Replace the real model; record which files it saw (to check they get deleted)."""
    seen = []

    def fake(path, title=None, description=None):
        seen.append(path)
        return fake_result(64, 40, 85)

    monkeypatch.setattr(pipeline, "analyze_video", fake)
    return seen


def upload(path, name=None, content_type="video/mp4"):
    return (name or path.name, open(path, "rb"), content_type)


# --- basic endpoints ---------------------------------------------------------------------
def test_health_reports_each_part():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["database"] is True and body["broker"] is True  # SQLite + eager Celery in tests
    assert set(body) == {"status", "database", "broker", "model_bundle"}


def test_unknown_job_is_404():
    assert client.get("/jobs/does-not-exist").status_code == 404


# --- the analyze flow -------------------------------------------------------------------------
@needs_ffmpeg
def test_analyze_creates_job_and_returns_result(video_6s, fake_model):
    r = client.post("/analyze", files={"video": upload(video_6s)}, data={"title": "My #first video"})
    assert r.status_code == 202
    job_id = r.json()["job_id"]
    j = client.get(f"/jobs/{job_id}").json()
    assert j["status"] == "done" and j["type"] == "analyze"
    assert j["result"]["hook_percentile"] == 64
    assert j["result"]["range"] == {"low": 40, "high": 85, "level": 80}
    assert "_contrib" not in j["result"]  # internal fields never leave the worker
    assert j["result"]["tips"]["source"] == "template" and len(j["result"]["tips"]["tips"]) == 3
    assert not any(__import__("pathlib").Path(p).exists() for p in fake_model)  # upload deleted


@needs_ffmpeg
def test_failed_job_reports_a_plain_error_and_deletes_the_file(video_6s, monkeypatch):
    seen = []

    def boom(path, *a, **k):
        seen.append(path)
        raise RuntimeError("internal detail that users must not see")

    monkeypatch.setattr(pipeline, "analyze_video", boom)
    job_id = client.post("/analyze", files={"video": upload(video_6s)}).json()["job_id"]
    j = client.get(f"/jobs/{job_id}").json()
    assert j["status"] == "failed" and "couldn't analyse" in j["error"] and "internal" not in j["error"]
    assert not __import__("pathlib").Path(seen[0]).exists()


@needs_ffmpeg
def test_compare_returns_both_results_and_a_verdict(video_6s, monkeypatch):
    results = iter([fake_result(80, 70, 90, {"cuts_first3s": 0.05}), fake_result(30, 20, 40, {"cuts_first3s": -0.02})])
    monkeypatch.setattr(pipeline, "analyze_video", lambda *a, **k: next(results))
    r = client.post("/compare", files={"video_a": upload(video_6s), "video_b": upload(video_6s)})
    assert r.status_code == 202
    j = client.get(f"/jobs/{r.json()['job_id']}").json()
    assert j["status"] == "done"
    c = j["result"]["comparison"]
    assert c["winner"] == "a" and not c["too_close"] and c["difference_points"] == 50
    assert c["why"] and "edit A" in c["why"][0]


# --- input validation -------------------------------------------------------------------------
@needs_ffmpeg
def test_wrong_file_type_is_rejected(video_6s):
    r = client.post("/analyze", files={"video": upload(video_6s, name="clip.avi", content_type="video/x-msvideo")})
    assert r.status_code == 415 and ".mp4 or .mov" in r.json()["detail"]


def test_text_file_renamed_to_mp4_is_rejected(tmp_path):
    fake = tmp_path / "notes.mp4"
    fake.write_text("this is not a video")
    r = client.post("/analyze", files={"video": upload(fake)})
    assert r.status_code == 422 and "couldn't read" in r.json()["detail"]


def test_too_big_is_rejected_and_not_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(uploads, "settings", dataclasses.replace(settings, max_upload_mb=1))
    big = tmp_path / "big.mp4"
    big.write_bytes(b"\0" * (1024 * 1024 + 10))
    before = set(settings.upload_dir.glob("*")) if settings.upload_dir.exists() else set()
    r = client.post("/analyze", files={"video": upload(big)})
    assert r.status_code == 413 and "1 MB" in r.json()["detail"]
    assert set(settings.upload_dir.glob("*")) == before  # the partial file was removed


@needs_ffmpeg
def test_too_short_is_rejected(video_4s):
    r = client.post("/analyze", files={"video": upload(video_4s)})
    assert r.status_code == 422 and "between 5 and 90 seconds" in r.json()["detail"]


@needs_ffmpeg
def test_too_long_is_rejected(video_6s, monkeypatch):
    monkeypatch.setattr(uploads, "settings", dataclasses.replace(settings, max_seconds=5.5))
    r = client.post("/analyze", files={"video": upload(video_6s)})
    assert r.status_code == 422 and "6.0 s long" in r.json()["detail"]


def test_overlong_title_is_rejected(tmp_path):
    f = tmp_path / "x.mp4"
    f.write_bytes(b"x")
    r = client.post("/analyze", files={"video": upload(f)}, data={"title": "a" * 301})
    assert r.status_code == 422


@needs_ffmpeg
def test_compare_rejects_bad_second_video_and_cleans_the_first(video_6s, tmp_path):
    bad = tmp_path / "b.txt"
    bad.write_text("nope")
    before = set(settings.upload_dir.glob("*")) if settings.upload_dir.exists() else set()
    r = client.post("/compare", files={"video_a": upload(video_6s), "video_b": upload(bad, content_type="text/plain")})
    assert r.status_code == 415
    assert set(settings.upload_dir.glob("*")) == before


# --- compare logic (no API) -------------------------------------------------------------------
def test_difference_below_the_measured_threshold_is_too_close_to_call():
    a, b = fake_result(52, 30, 75), fake_result(50, 28, 74)
    a["_too_close_points"] = b["_too_close_points"] = 4.0  # measured on val pairs in models/final.py
    c = pipeline.compare_results(a, b)
    assert c["too_close"] and c["winner"] is None and "Too close to call" in c["verdict"]
    assert c["threshold_points"] == 4.0


def test_difference_at_or_above_the_threshold_has_a_winner():
    a, b = fake_result(56, 30, 75), fake_result(52, 28, 74)
    a["_too_close_points"] = b["_too_close_points"] = 4.0
    c = pipeline.compare_results(a, b)
    assert c["winner"] == "a" and not c["too_close"]


def test_twelve_point_rule_at_the_boundary():
    """The served threshold is 12 points: 11 apart is too close to call, 12 apart names a winner."""
    for gap, too_close in [(11, True), (12, False)]:
        a, b = fake_result(60, 30, 80), fake_result(60 - gap, 30, 80)
        a["_too_close_points"] = b["_too_close_points"] = 12.0
        c = pipeline.compare_results(a, b)
        assert c["too_close"] is too_close and (c["winner"] is None) is too_close, gap


def test_range_overlap_is_intersection_over_union():
    assert pipeline.range_overlap({"low": 0, "high": 50}, {"low": 25, "high": 75}) == pytest.approx(1 / 3)
    assert pipeline.range_overlap({"low": 0, "high": 10}, {"low": 20, "high": 30}) == 0


# --- hardening: rate limit, clean-up, models only in the worker ----------------------------
def test_rate_limit_refuses_the_eleventh_analysis_per_ip(video_6s, fake_model, monkeypatch):
    from virallens.serving import api
    from virallens.serving.ratelimit import RateLimiter

    monkeypatch.setattr(api, "limiter", RateLimiter(per_hour=10))
    for _ in range(10):
        assert client.post("/analyze", files={"video": upload(video_6s)}).status_code == 202
    r = client.post("/analyze", files={"video": upload(video_6s)})
    assert r.status_code == 429 and "10 per hour" in r.json()["detail"]
    assert int(r.headers["Retry-After"]) > 0
    assert len(fake_model) == 10  # the refused upload never reached the worker


def test_rate_limit_counts_a_compare_as_two_and_is_per_ip():
    from virallens.serving.ratelimit import RateLimiter

    lim = RateLimiter(per_hour=3)
    assert lim.allow("1.1.1.1", cost=2, now=0) and not lim.allow("1.1.1.1", cost=2, now=1)  # 2 + 2 > 3
    assert lim.allow("1.1.1.1", cost=1, now=2)
    assert lim.allow("2.2.2.2", cost=2, now=2)  # another visitor has their own count
    assert lim.allow("1.1.1.1", cost=2, now=3601)  # an hour later the old hits are forgotten


@needs_ffmpeg
def test_compare_deletes_both_uploads(video_6s, monkeypatch):
    seen = []

    def fake(path, title=None, description=None):
        seen.append(path)
        return fake_result(60, 40, 80)

    monkeypatch.setattr(pipeline, "analyze_video", fake)
    r = client.post("/compare", files={"video_a": upload(video_6s), "video_b": upload(video_6s)})
    assert r.status_code == 202 and len(seen) == 2
    assert not any(__import__("pathlib").Path(p).exists() for p in seen)


def test_cleanup_deletes_only_uploads_older_than_an_hour(tmp_path):
    import os
    import time

    old, new = tmp_path / "old.mp4", tmp_path / "new.mp4"
    old.write_bytes(b"x")
    new.write_bytes(b"x")
    two_hours_ago = time.time() - 7200
    os.utime(old, (two_hours_ago, two_hours_ago))
    assert uploads.cleanup_old(3600, tmp_path) == 1
    assert not old.exists() and new.exists()


def test_api_never_loads_the_models():
    """Models (LightGBM, PyTorch/CLIP) load only in the worker; the API process stays small."""
    from conftest import run_isolated

    run_isolated("""
        import sys
        import virallens.serving.api as api
        from fastapi.testclient import TestClient
        TestClient(api.app).get("/health")
        loaded = [m for m in ("lightgbm", "torch", "transformers", "virallens.serving.pipeline") if m in sys.modules]
        assert not loaded, loaded
    """)
