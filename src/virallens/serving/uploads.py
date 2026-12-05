"""Check an uploaded video before any work is queued: type, size, length.

Product rules: mp4 or mov only, at most 100 MB, 5 to 90 seconds long.
Every rejection raises UploadError with a clear message and an HTTP status; the file is deleted.
"""

from __future__ import annotations

import json
import subprocess
import time
import uuid
from pathlib import Path

from virallens.serving.settings import settings

ALLOWED_EXTENSIONS = {".mp4", ".mov"}
# What browsers send for these files. Some send a generic type, so the extension and ffprobe decide.
ALLOWED_TYPES = {"video/mp4", "video/quicktime", "application/octet-stream", "", None}
CHUNK = 1024 * 1024  # copy 1 MB at a time: never hold a 100 MB upload in memory


class UploadError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def check_type(filename: str | None, content_type: str | None) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS or content_type not in ALLOWED_TYPES:
        raise UploadError(
            415,
            f"Please upload an .mp4 or .mov video (got '{ext or 'no extension'}'"
            f"{f', {content_type}' if content_type else ''}).",
        )
    return ext


def save_limited(src, ext: str, max_bytes: int | None = None) -> Path:
    """Copy the upload to UPLOAD_DIR under a random name, stopping as soon as it passes the size limit."""
    max_bytes = max_bytes or settings.max_upload_mb * 1024 * 1024
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    # A random name: the user's filename never touches the file system (no path tricks).
    dest = settings.upload_dir / f"{uuid.uuid4().hex}{ext}"
    size = 0
    with open(dest, "wb") as out:
        while chunk := src.read(CHUNK):
            size += len(chunk)
            if size > max_bytes:
                out.close()
                dest.unlink(missing_ok=True)
                raise UploadError(413, f"The video is larger than {max_bytes // (1024 * 1024)} MB.")
            out.write(chunk)
    if size == 0:
        dest.unlink(missing_ok=True)
        raise UploadError(422, "The file is empty.")
    return dest


def video_duration(path: Path) -> float:
    """Duration in seconds of the file's video stream; raises UploadError if it isn't a readable video."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_type,duration:format=duration",
        "-of",
        "json",
        str(path),
    ]
    try:
        info = json.loads(subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True).stdout)
        if not info.get("streams"):
            raise ValueError("no video stream")
        d = info["streams"][0].get("duration") or info["format"]["duration"]
        return float(d)
    except Exception:
        raise UploadError(422, "We couldn't read this file as a video. Is it a working .mp4 or .mov?") from None


def check_length(path: Path) -> float:
    d = video_duration(path)
    if not settings.min_seconds <= d <= settings.max_seconds:
        raise UploadError(
            422,
            f"The video is {d:.1f} s long; please upload one between "
            f"{settings.min_seconds:.0f} and {settings.max_seconds:.0f} seconds.",
        )
    return d


def accept(src, filename: str | None, content_type: str | None) -> Path:
    """All checks in order (cheap first). Returns the saved path; on any failure nothing is left on disk."""
    ext = check_type(filename, content_type)
    path = save_limited(src, ext)
    try:
        check_length(path)
    except UploadError:
        path.unlink(missing_ok=True)
        raise
    return path


def cleanup_old(max_age_s: int | None = None, folder: Path | None = None) -> int:
    """Delete uploads older than max_age_s (default 1 hour). The worker deletes each file right after its
    job; this catches anything left behind (a crashed worker, a job that never ran). Returns the count."""
    folder = Path(folder or settings.upload_dir)
    max_age_s = settings.upload_max_age_s if max_age_s is None else max_age_s
    if not folder.exists():
        return 0
    cutoff, n = time.time() - max_age_s, 0
    for p in folder.iterdir():
        if p.is_file() and p.stat().st_mtime < cutoff:
            p.unlink(missing_ok=True)
            n += 1
    return n
