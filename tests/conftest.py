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

# pytest runs every test in ONE process, and a few tests use FAISS while others load LightGBM. On macOS
# their two OpenMP copies clash (see virallens/__init__.py); with FAISS loaded first, the small
# LightGBM work in these tests is fine. The app and training scripts never mix the two at all.
try:
    import faiss  # noqa: F401
except ImportError:
    pass
import subprocess
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="virallens-tests-"))
os.environ["CELERY_EAGER"] = "1"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'jobs.sqlite'}"
os.environ["UPLOAD_DIR"] = str(_TMP / "uploads")
os.environ["LLM_PROVIDER"] = "template"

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
