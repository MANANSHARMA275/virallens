"""Make the hero phone's looping clip: a self-made 4-second "3, 2, 1, GO" countdown.

Run from the repo root:
    uv run python web/scripts/make_hero_clip.py

Every frame is drawn here with Pillow + NumPy (halftone glow, story bars, countdown) and piped to
ffmpeg. The only outside ingredients are two OFL-licensed Google Fonts (Anton, JetBrains Mono),
downloaded from the google/fonts GitHub repository at run time (see web/CREDITS.md).
"""

from __future__ import annotations

import subprocess
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "public" / "media"
W, H, FPS, SECONDS = 432, 936, 30, 4
INK, PAPER, ACCENT = (10, 10, 11), (236, 233, 226), (212, 255, 58)
FONTS = {
    "anton": "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf",
    "mono": "https://github.com/google/fonts/raw/main/ofl/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf",
}


def font_files(tmp: Path) -> dict[str, Path]:
    out = {}
    for name, url in FONTS.items():
        out[name] = tmp / f"{name}.ttf"
        urllib.request.urlretrieve(url, out[name])
    return out


def halftone(t: float) -> np.ndarray:
    """A grid of dots; dot size follows a lime glow that drifts across the screen."""
    cell = 12
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    cy, cx = (ys // cell + 0.5) * cell, (xs // cell + 0.5) * cell
    gx = W * (0.5 + 0.35 * np.sin(2 * np.pi * t / SECONDS))
    gy = H * (0.45 + 0.2 * np.cos(2 * np.pi * t / SECONDS))
    glow = np.exp(-(((cx - gx) / (W * 0.55)) ** 2 + ((cy - gy) / (H * 0.4)) ** 2))
    r = glow * cell * 0.48
    inside = (np.hypot(xs - cx, ys - cy) < r).astype(np.float32)
    img = np.empty((H, W, 3), np.float32)
    for c in range(3):
        img[..., c] = INK[c] + (ACCENT[c] * 0.55 - INK[c]) * inside * (0.35 + 0.65 * glow)
    return img.clip(0, 255).astype(np.uint8)


def frame(i: int, fonts: dict[str, Path]) -> Image.Image:
    t = i / FPS
    img = Image.fromarray(halftone(t))
    d = ImageDraw.Draw(img)
    # Story-style progress bars at the top, one per second.
    for k in range(SECONDS):
        x0 = 18 + k * (W - 36) / SECONDS
        x1 = x0 + (W - 36) / SECONDS - 6
        d.rounded_rectangle([x0, 22, x1, 26], 2, fill=(70, 70, 74))
        fill = min(1.0, max(0.0, t - k))
        if fill > 0:
            d.rounded_rectangle([x0, 22, x0 + (x1 - x0) * fill, 26], 2, fill=PAPER)
    # The countdown: each second a new word pops in (scales down from 130% and fades in).
    k = int(t)
    word = ["3", "2", "1", "GO"][k]
    local = t - k
    pop = 1 - (1 - min(1.0, local / 0.35)) ** 3  # ease-out over the first 0.35 s
    size = int((430 if word != "GO" else 300) * (1.3 - 0.3 * pop))
    f = ImageFont.truetype(str(fonts["anton"]), size)
    colour = ACCENT if word in ("1", "GO") else PAPER
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((W / 2, H / 2), word, font=f, fill=colour + (int(255 * pop),), anchor="mm")
    img.paste(layer, (0, 0), layer)
    m = ImageFont.truetype(str(fonts["mono"]), 18)
    d.text((W / 2, H - 70), f"0:0{k} / HOOK", font=m, fill=PAPER, anchor="mm")
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        fonts = font_files(Path(tmp))
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", "-an", str(OUT / "hook-loop.mp4")]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(FPS * SECONDS):
            proc.stdin.write(np.asarray(frame(i, fonts)).tobytes())
        proc.stdin.close()
        proc.wait()
        frame(int(FPS * 2.5), fonts).convert("RGB").save(OUT / "hook-poster.jpg", quality=82)
    print("wrote", OUT / "hook-loop.mp4", f"{(OUT / 'hook-loop.mp4').stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
