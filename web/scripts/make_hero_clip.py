"""Make the home page clip: a self-made 6-second "3, 2, 1, Go" countdown, with sound.

Run from the repo root:
    uv run python web/scripts/make_hero_clip.py

The same made-up clip is used twice on the home page: in the hero (the timeline's playhead follows it) and
as the example report (a real analysis of this clip by the API, saved in web/src/data/example-report.json).
It must never be a dataset video, so every frame and every sample is drawn here:
- picture: Pillow + NumPy, piped to ffmpeg. Each number is its own shot on a slightly different background,
  so the cut detector sees real cuts at 1, 2 and 3 s.
- sound: NumPy. A short beep on each number with silence in between (so the timeline shows silent
  stretches), a louder tone on "Go", then a soft chord.
The only outside ingredients are two OFL-licensed Google Fonts (Schibsted Grotesk, IBM Plex Mono),
downloaded from the google/fonts GitHub repository at run time (see web/CREDITS.md).
"""

from __future__ import annotations

import subprocess
import tempfile
import urllib.request
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "public" / "media"
W, H, FPS, SECONDS, SR = 432, 768, 30, 6, 44100
TEXT, MUTED, RED = (236, 236, 236), (163, 166, 173), (255, 74, 46)
BACKGROUNDS = [(22, 23, 25), (44, 58, 82), (92, 62, 48), (22, 23, 25)]  # one per shot (3, 2, 1, Go): different enough that each change is a real cut
FONTS = {
    "sans": "https://github.com/google/fonts/raw/main/ofl/schibstedgrotesk/SchibstedGrotesk%5Bwght%5D.ttf",
    "mono": "https://github.com/google/fonts/raw/main/ofl/ibmplexmono/IBMPlexMono-Regular.ttf",
}


def font_files(tmp: Path) -> dict[str, Path]:
    out = {}
    for name, url in FONTS.items():
        out[name] = tmp / f"{name}.ttf"
        urllib.request.urlretrieve(url, out[name])
    return out


def bold(path: Path, size: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(path), size)
    try:
        f.set_variation_by_axes([700])  # the variable font's weight axis
    except OSError:
        pass
    return f


def frame(i: int, fonts: dict[str, Path]) -> Image.Image:
    t = i / FPS
    shot = min(3, int(t))
    img = Image.new("RGB", (W, H), BACKGROUNDS[shot])
    d = ImageDraw.Draw(img)
    local = t - shot
    # each word eases in over 0.25 s from half strength (so the very first frame already shows "3")
    pop = 0.5 + 0.5 * (1 - (1 - min(1.0, local / 0.25)) ** 3)
    if shot < 3:
        word, colour, size = str(3 - shot), TEXT, 300
    else:
        word, colour, size = "Go", RED, 210
    f = bold(fonts["sans"], int(size * (1.15 - 0.15 * pop)))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((W / 2, H * 0.46), word, font=f, fill=colour + (int(255 * pop),), anchor="mm")
    img.paste(layer, (0, 0), layer)
    if shot == 3:
        # after "Go": three bars slide in, so the end of the clip has movement
        for k in range(3):
            p = min(1.0, max(0.0, (t - 3.4 - k * 0.25) / 0.6))
            if p <= 0.02:
                continue
            p = 1 - (1 - p) ** 3
            y = H * 0.68 + k * 26
            d.rounded_rectangle([W * 0.18, y, W * 0.18 + (W * 0.64) * p * (1 - k * 0.22), y + 12], 4, fill=MUTED)
    # a small timecode, like an editor's viewer
    m = ImageFont.truetype(str(fonts["mono"]), 20)
    d.text((W / 2, H - 48), f"00:0{int(t)}.{int((t % 1) * 10)}", font=m, fill=MUTED, anchor="mm")
    return img


def sound() -> np.ndarray:
    """Beeps at 0, 1 and 2 s (silence between them), a louder tone on Go, then a soft chord."""
    t = np.arange(SECONDS * SR) / SR
    y = np.zeros_like(t)

    def tone(start: float, length: float, freq: float, level: float, fade: float = 0.02) -> None:
        idx = (t >= start) & (t < start + length)
        local = t[idx] - start
        env = np.minimum(1, np.minimum(local / fade, (length - local) / fade))
        y[idx] += level * env * np.sin(2 * np.pi * freq * t[idx])

    for k in range(3):
        tone(k, 0.18, 660, 0.25)
    tone(3.0, 0.5, 990, 0.6)
    for freq in (262, 330, 392):  # C major, quiet, from 3.6 s to the end
        tone(3.6, SECONDS - 3.6, freq, 0.07, fade=0.3)
    return (np.clip(y, -1, 1) * 32767).astype(np.int16)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmpd = Path(tmp)
        fonts = font_files(tmpd)
        wav = tmpd / "sound.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(sound().tobytes())
        out = OUT / "countdown.mp4"
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart", str(out)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(FPS * SECONDS):
            proc.stdin.write(np.asarray(frame(i, fonts)).tobytes())
        proc.stdin.close()
        proc.wait()
        frame(int(FPS * 3.9), fonts).save(OUT / "countdown-poster.jpg", quality=85)
    print("wrote", out, f"{out.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
