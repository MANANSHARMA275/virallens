"""Shared test setup.

The app reads its settings when first imported, so the test environment is set HERE, at the top,
before any test module imports virallens.serving:
- CELERY_EAGER=1: tasks run inline inside the API call (no Redis, no worker process)
- a throwaway SQLite database and upload folder per test session
- LLM_PROVIDER=template: tests never call a real LLM

Tests marked @pytest.mark.slow need the real data and models; CI skips them with -m "not slow".
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="virallens-tests-"))
os.environ["CELERY_EAGER"] = "1"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'jobs.sqlite'}"
os.environ["UPLOAD_DIR"] = str(_TMP / "uploads")
os.environ["LLM_PROVIDER"] = "template"
os.environ["RATE_LIMIT_PER_HOUR"] = "1000"  # the API tests upload many times; test_rate_limit_* use their own limiter


def run_isolated(code: str) -> None:
    """Run test code in a fresh Python process. For the few tests that use FAISS: pytest runs every test
    in ONE process, and on macOS FAISS and LightGBM each bring their own OpenMP library; once both are
    loaded, LightGBM can crash (exit 139). Loading FAISS first did NOT protect the slow tests that load
    the real model (seen 5 Dec), so FAISS never enters the pytest process at all."""
    subprocess.run([sys.executable, "-c", textwrap.dedent(code)], check=True, timeout=120)


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def make_video(path: Path, seconds: float, audio: bool = True) -> Path:
    """A tiny synthetic test video (grey, 160x284) of the given length."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s=160x284:d={seconds}:r=10"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, check=True)
    return path


@pytest.fixture(scope="session")
def video_6s(tmp_path_factory):
    return make_video(tmp_path_factory.mktemp("v") / "six.mp4", 6)


@pytest.fixture(scope="session")
def video_4s(tmp_path_factory):
    return make_video(tmp_path_factory.mktemp("v") / "four.mp4", 4)
