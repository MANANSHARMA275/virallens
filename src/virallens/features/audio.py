"""Hand-made audio features for one file: loudness in the hook vs the rest, silence, tempo.

from virallens.features.audio import audio_features
audio_features("data/videos/<Id>.mp4")  -> dict of numbers (NaN when there is no audio)
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

SR = 16_000  # 16 kHz mono: plenty for loudness and rhythm, 3x less data than 48 kHz
HOOK_SECONDS = 3.0
SILENCE_DB = -40.0  # quieter than this (relative to full scale) counts as silence
FRAME, HOP = 1024, 512  # analysis window ~64 ms, step ~32 ms
MAX_SECONDS = 90  # cap: tempo doesn't need more, and it bounds memory


def load_audio(path: str | Path) -> np.ndarray:
    """Decode the audio track to a float32 mono waveform at 16 kHz. Empty array if there is no audio."""
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-t",
        str(MAX_SECONDS),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(SR),
        "-f",
        "f32le",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=180)
    # No audio stream: ffmpeg outputs nothing (and may complain). That's a normal case, not an error.
    return np.frombuffer(proc.stdout, dtype=np.float32)


def rms_db(y: np.ndarray) -> np.ndarray:
    """Loudness per short window, in decibels relative to full scale (0 dB = loudest possible)."""
    import librosa

    rms = librosa.feature.rms(y=y, frame_length=FRAME, hop_length=HOP)[0]
    return 20 * np.log10(np.maximum(rms, 1e-10))


def audio_features(path: str | Path) -> dict:
    nan = float("nan")
    empty = {
        "has_audio": 0,
        "loudness_db_first3s": nan,
        "loudness_db_rest": nan,
        "loudness_jump_db": nan,
        "silence_share": nan,
        "silence_share_first3s": nan,
        "tempo_bpm": nan,
    }
    y = load_audio(path)
    if len(y) < SR // 2:  # under half a second of sound: treat as no audio
        return empty

    db = rms_db(y)
    times = np.arange(len(db)) * HOP / SR
    hook, rest = db[times < HOOK_SECONDS], db[times >= HOOK_SECONDS]

    def mean_db(x):
        # Average the energy, not the decibels (decibels are logarithmic), then convert back.
        return float(10 * np.log10(np.mean(10 ** (x / 10)))) if len(x) else nan

    first, later = mean_db(hook), mean_db(rest)
    try:
        import librosa

        tempo = float(np.atleast_1d(librosa.feature.tempo(y=y, sr=SR))[0])
    except Exception:
        tempo = nan
    return {
        "has_audio": 1,
        "loudness_db_first3s": first,
        "loudness_db_rest": later,
        # Positive = the hook is louder than the rest of the video.
        "loudness_jump_db": first - later if not np.isnan(later) else nan,
        "silence_share": float(np.mean(db < SILENCE_DB)),
        "silence_share_first3s": float(np.mean(hook < SILENCE_DB)) if len(hook) else nan,
        "tempo_bpm": tempo,
    }
