"""Uploads are brought into the training videos' format; files already in it are left alone."""

import subprocess

from virallens.serving.normalize import describe, needs_normalizing, normalize


def _video(path, size, fps, seconds=2):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s={size}:d={seconds}:r={fps}"]
    cmd += ["-f", "lavfi", "-i", f"sine=d={seconds}", "-c:a", "aac", "-shortest"]
    subprocess.run(cmd + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def test_training_format_file_is_used_as_is(tmp_path):
    src = _video(tmp_path / "in.mp4", "480x852", 30)
    assert normalize(src, tmp_path) == src  # no re-encode, so features match the stored ones exactly


def test_phone_export_is_scaled_to_training_format(tmp_path):
    src = _video(tmp_path / "phone.mp4", "1080x1920", 60)
    assert needs_normalizing(describe(src))
    out = normalize(src, tmp_path)
    info = describe(out)
    assert out != src and info["width"] == 480 and abs(info["fps"] - 60) < 0.5  # 60 fps exists in training
    assert info["codec"] == "h264" and info["audio_codec"] == "aac"
    assert not needs_normalizing(info)  # normalising twice changes nothing


def test_slow_motion_is_brought_to_30_fps(tmp_path):
    out = normalize(_video(tmp_path / "slowmo.mp4", "480x852", 120, seconds=1), tmp_path)
    assert abs(describe(out)["fps"] - 30) < 0.5  # faster than any training video
