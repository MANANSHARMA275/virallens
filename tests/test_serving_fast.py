"""Fast tests for the serving helpers that don't need models: text features, reasons, calibration."""

from __future__ import annotations

import numpy as np
import pytest

from virallens.features.tabular import SERVING_FEATURES, build
from virallens.models.final import conformal_offset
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
    assert g["label"] == "What the video looks like overall" and g["direction"] == "up"


def test_pca_parts_are_summed_into_one_reason():
    assert pipeline.reason_key("clip_pc7") == "clip_pc"
    assert pipeline.reason_key("text_pc0") == "text_pc"
    assert pipeline.reason_key("cuts_first3s") == "cuts_first3s"


def test_conformal_offset_reaches_the_target_coverage():
    rng = np.random.default_rng(0)
    y = rng.uniform(0, 1, 2000)
    lo, hi = np.full_like(y, 0.3), np.full_like(y, 0.6)  # a range that is far too narrow (30% coverage)
    off = conformal_offset(y, lo, hi, level=0.8)
    inside = ((y >= lo - off) & (y <= hi + off)).mean()
    assert inside == pytest.approx(0.8, abs=0.02)
