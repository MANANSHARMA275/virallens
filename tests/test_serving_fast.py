"""Fast tests for the serving helpers that don't need models: text features, reasons, calibration."""

from __future__ import annotations

import numpy as np
import pytest

from virallens.features.tabular import SERVING_FEATURES, build
from virallens.models.evaluate import conformal_offset
from virallens.serving import pipeline


def test_upload_hashtags_are_counted_like_the_dataset():
    # SnapUGC replaced '#' with spaces; the app does the same, so '#beach #diving' counts as 2 hashtags.
    row = build(pipeline.text_table("My #beach #diving trip", None)).iloc[0]
    assert row["hashtag_count"] == 2 and row["has_title"] == 1 and row["title_word_count"] == 4


def test_upload_without_text_or_link_gets_zeros():
    row = build(pipeline.text_table(None, "   ")).iloc[0]  # whitespace-only = missing, as in ingest
    assert row[SERVING_FEATURES].sum() == 0
    assert "is_bolt_domain" not in SERVING_FEATURES  # an upload has no link, so the app never uses it


def test_reason_text_is_plain_and_signed():
    r = pipeline.describe("seconds_to_first_cut", 4.2, -0.034)
    assert r["text"] == "Time to the first cut (4.2 s) lowers the predicted hook by about 3.4 points."
    assert r["direction"] == "down" and r["effect_points"] == -3.4
    g = pipeline.describe("clip_pc", None, 0.02)
    assert g["label"] == "Visual content (what the video looks like)" and g["direction"] == "up"


def test_pca_parts_are_summed_into_one_reason():
    assert pipeline.reason_key("clip_pc7") == "clip_pc"
    assert pipeline.reason_key("cuts_first3s") == "cuts_first3s"


def test_reasons_and_tips_never_mention_speech():
    """The served model has no speech input (Whisper dropped), so no reason or tip text may claim it."""
    import re

    from virallens.serving import explain

    texts = list(pipeline.GROUPS.values()) + [label for label, _ in pipeline.LABELS.values()]
    texts.append(open(explain.__file__).read())  # tip prompts and rule-based templates
    for t in texts:
        assert not re.search(r"speech|speak|transcri|whisper|what is said", t, re.I), t[:80]


def test_conformal_offset_reaches_the_target_coverage():
    rng = np.random.default_rng(0)
    y = rng.uniform(0, 1, 2000)
    lo, hi = np.full_like(y, 0.3), np.full_like(y, 0.6)  # a range that is far too narrow (30% coverage)
    off = conformal_offset(y, lo, hi, level=0.8)
    inside = ((y >= lo - off) & (y <= hi + off)).mean()
    assert inside == pytest.approx(0.8, abs=0.02)


# --- "no audio" is filled the same way in training and in the app -------------------------------
@pytest.fixture(scope="module")
def silent_upload(tmp_path_factory):
    from conftest import make_video

    return make_video(tmp_path_factory.mktemp("silent") / "silent.mp4", 6, audio=False)


class _NoEncodeModel:
    """Stands in for MiniLM: empty text must give zeros WITHOUT running the model."""

    def get_embedding_dimension(self):
        return 384

    def encode(self, *a, **k):
        raise AssertionError("empty text must not be encoded")


def test_silent_video_gets_the_training_fill_values(silent_upload):
    from virallens.features.audio import audio_features
    from virallens.features.embeddings import speech_or_empty
    from virallens.features.text import embed

    a = audio_features(silent_upload)
    assert a["has_audio"] == 0 and all(np.isnan(a[k]) for k in a if k != "has_audio")  # NaN = "missing"
    speech = speech_or_empty(silent_upload)  # the SAME function the training pass uses
    assert speech["transcript"] == "" and speech["error"] == "no audio track"
    asr = embed([speech["transcript"]], model=_NoEncodeModel())
    assert asr.shape == (1, 384) and not asr.any()  # all-zero speech embedding, has_speech = 0


def test_silent_video_gets_a_warning():
    assert pipeline.warnings_for({"has_audio": 0}) and not pipeline.warnings_for({"has_audio": 1})


def test_serving_path_runs_without_training_packages():
    """The server image has no MLflow (research tools aren't installed). Seen 5 Dec: text_score imported
    the training module -> every analysis in Docker failed. Block mlflow and run the real function."""
    from conftest import run_isolated

    run_isolated("""
        import sys
        sys.modules["mlflow"] = None  # importing it now raises ImportError, like on the server
        import numpy as np, pandas as pd
        from types import SimpleNamespace
        from virallens.features.tabular import FEATURES
        from virallens.features.text import fit_tfidf
        from virallens.serving import pipeline

        tfidf = fit_tfidf(pd.Series(["beach day", "day trip", "beach trip"]), min_df=1)
        bundle = SimpleNamespace(tfidf=tfidf, text_model=SimpleNamespace(predict=lambda X: np.array([0.4])))
        feats = {"tabular": {k: 0 for k in FEATURES}, "text": "beach day", "txt": np.zeros(384, np.float32)}
        assert abs(pipeline.text_score(feats, bundle) - 0.4) < 1e-9
        assert not [m for m in sys.modules if m.startswith("virallens.models.")], "training code imported"
    """)
