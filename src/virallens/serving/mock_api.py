"""A MOCK version of the API for building and reviewing the website before the real model exists.

    uv run uvicorn virallens.serving.mock_api:app --port 8000

It is the real FastAPI app (same validation, same jobs table, same JSON shapes), with two swaps:
- the model is replaced by a fake that returns a clearly labelled placeholder result after ~4 s,
- jobs run in a background thread instead of Celery + Redis (nothing else to start).
Never deploy this: every result it returns says "MOCK" and carries a placeholder warning.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

# Settings are read at import time, so set them before importing the app.
ROOT = Path(__file__).resolve().parents[3]
os.environ.setdefault("CELERY_EAGER", "1")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{ROOT / 'data' / 'mock_jobs.sqlite'}")
os.environ.setdefault("LLM_PROVIDER", "template")

from virallens.serving import pipeline, worker  # noqa: E402
from virallens.serving.api import app  # noqa: E402, F401  (uvicorn serves this)

FAKE_DELAY_S = 4.0


def fake_analyze(path, title=None, description=None) -> dict:
    """A placeholder result shaped exactly like analyze_video's. Varies a little with the file size."""
    time.sleep(FAKE_DELAY_S)  # long enough to see the scanning animation
    p = 35 + Path(path).stat().st_size % 40
    reasons = [
        ("seconds_to_first_cut", "Time to the first cut", "2.4 s", 3.1),
        ("clip_pc", "What the video looks like overall", None, 2.2),
        ("silence_share_first3s", "Silence in the first 3 seconds", "40%", -1.8),
        ("text_pc", "What your title and description are about", None, 1.2),
        ("loudness_db_first3s", "Loudness in the first 3 seconds", "-24 dB", -0.9),
    ]
    contrib = {k: e / 100 for k, _, _, e in reasons}
    return {
        "hook_percentile": p,
        "headline": f"Your hook is better than about {p}% of short videos in our dataset.",
        "range": {"low": max(0, p - 28), "high": min(100, p + 26), "level": 80},
        "reasons": [pipeline.describe(k, None, contrib[k]) | {"value": v} for k, _, v, _ in reasons],
        "similar": [
            {
                "similarity": round(0.93 - i * 0.02, 3),
                "hook_score": d * 10 - 5,
                "hook_decile": d,
                "duration_s": dur,
                "cuts_first3s": c,
                "has_audio": 1,
            }
            for i, (d, dur, c) in enumerate([(7, 9.4, 2), (5, 12.1, 1), (8, 7.8, 3), (4, 15.0, 0), (6, 10.2, 1)])
        ],
        "video": {
            "duration_s": 10.0,
            "has_audio": 1,
            "cuts_first3s": 2,
            "seconds_to_first_cut": 2.4,
            "loudness_db_first3s": -24.0,
            "silence_share_first3s": 0.4,
            "is_vertical": 1,
            "has_title": int(bool(title)),
            "has_description": int(bool(description)),
        },
        "model": {
            "name": "MOCK model (placeholder)",
            "test_srocc": 0.0,
            "test_srocc_ci": [0.0, 0.0],
            "range_coverage": 0.0,
        },
        "warnings": ["MOCK API: this is a placeholder result, not a real prediction."],
        "disclaimer": pipeline.DISCLAIMER,
        "seconds": FAKE_DELAY_S,
        "_contrib": contrib,
    }


pipeline.analyze_video = fake_analyze


def _in_thread(task):
    # .delay() normally sends a message to Redis; here it just runs the same task in a thread.
    return lambda *args: threading.Thread(target=task, args=args, daemon=True).start()


worker.analyze_task.delay = _in_thread(worker.analyze_task)
worker.compare_task.delay = _in_thread(worker.compare_task)
