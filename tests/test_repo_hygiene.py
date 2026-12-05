"""Checks on what git tracks, so a video can't slip into the public repo by accident.

.gitignore already ignores video files, but `git add -f` or a changed ignore rule would get past it.
This test looks at what git actually tracks, so CI goes red if that ever happens.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm", ".mkv", ".avi")
# The one allowed video: our own code-drawn hero clip (see DECISIONS.md). Exact path, no wildcard.
ALLOWED_VIDEOS = {"web/public/media/countdown.mp4"}


def tracked_files() -> list[str]:
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    return out.stdout.splitlines()


def test_no_video_files_tracked_except_the_hero_clip():
    videos = {f for f in tracked_files() if f.lower().endswith(VIDEO_EXTENSIONS)}
    assert videos <= ALLOWED_VIDEOS, f"video files tracked by git: {sorted(videos - ALLOWED_VIDEOS)}"


def test_hero_clip_generator_is_kept():
    # If the clip is ever lost or needs changing, it can be remade from code.
    assert "web/scripts/make_hero_clip.py" in tracked_files()
