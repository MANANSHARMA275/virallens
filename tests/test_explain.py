"""LLM tips: validation, the number check and the fallback template. No real LLM is called."""

from __future__ import annotations

import json

import pytest
from test_api import fake_result

from virallens.serving import explain


@pytest.fixture
def result():
    r = fake_result(42, 20, 70)
    r["reasons"] = [
        {
            "feature": "seconds_to_first_cut",
            "label": "Time to the first cut",
            "value": "4.2 s",
            "effect_points": -3.4,
            "direction": "down",
            "text": "",
        },
        {
            "feature": "silence_share_first3s",
            "label": "Silence in the first 3 seconds",
            "value": "60%",
            "effect_points": -2.1,
            "direction": "down",
            "text": "",
        },
        {
            "feature": "clip_pc",
            "label": "What the video looks like overall",
            "value": None,
            "effect_points": 1.8,
            "direction": "up",
            "text": "",
        },
    ]
    return r


def llm_says(monkeypatch, text):
    monkeypatch.setitem(explain.PROVIDERS, "ollama", lambda inp: (text, "llm:ollama/test"))


def test_template_tips_are_three_and_use_only_input_numbers(result):
    inp = explain.build_input(result)
    tips = explain.template_tips(inp)
    assert len(tips) == 3
    assert explain.unknown_numbers(tips, inp) == []
    assert "4.2 s" in tips[0] and "3.4 points" in tips[0]


def test_good_llm_answer_is_used(monkeypatch, result):
    llm_says(
        monkeypatch,
        json.dumps(
            {
                "tips": [
                    "Your first cut comes at 4.2 s, costing about 3.4 points; cut sooner to keep people watching.",
                    "60% of your first 3 seconds is silent, costing about 2.1 points: start with sound right away.",
                    "Your opening image helps, adding about 1.8 points: keep it.",
                ]
            }
        ),
    )
    out = explain.make_tips(result, provider="ollama")
    assert out["source"] == "llm:ollama/test" and len(out["tips"]) == 3


def test_invented_number_falls_back_to_template(monkeypatch, result):
    llm_says(
        monkeypatch,
        json.dumps(
            {
                "tips": [
                    "Videos with 3 hashtags get 40% more views, so add hashtags.",
                    "Cut sooner than 4.2 s to keep people watching.",
                    "Start with sound in the first 3 seconds of the video.",
                ]
            }
        ),
    )
    out = explain.make_tips(result, provider="ollama")
    assert out["source"] == "template"


def test_wrong_number_of_tips_falls_back(monkeypatch, result):
    llm_says(monkeypatch, json.dumps({"tips": ["Cut sooner to keep people watching longer."]}))
    assert explain.make_tips(result, provider="ollama")["source"] == "template"


def test_non_json_answer_falls_back(monkeypatch, result):
    llm_says(monkeypatch, "Sure! Here are some tips: cut faster, be louder, smile.")
    assert explain.make_tips(result, provider="ollama")["source"] == "template"


def test_unreachable_ollama_falls_back(monkeypatch, result):
    monkeypatch.setattr(
        explain, "settings", explain.settings.__class__(ollama_url="http://127.0.0.1:9", llm_timeout_s=1)
    )
    assert explain.make_tips(result, provider="ollama")["source"] == "template"


def test_numbers_inside_text_values_are_allowed(result):
    inp = explain.build_input(result)
    assert explain.unknown_numbers(["Your first cut comes at 4.2 s and 60% is silent."], inp) == []
    assert 25.0 in explain.unknown_numbers(["Post in the evening for 25% more reach."], inp)


def test_tip_with_a_field_name_falls_back_to_template(monkeypatch, result):
    """Seen with llama3.2:3b on 5 Dec: 'Use visual content ... (effect_points: 27.9)'."""
    llm_says(
        monkeypatch,
        json.dumps(
            {
                "tips": [
                    "Your first cut comes at 4.2 s; cut sooner (effect_points: 3.4).",
                    "60% of your first 3 seconds is silent, so start with sound right away.",
                    "Your opening image helps: keep it.",
                ]
            }
        ),
    )
    out = explain.make_tips(result, provider="ollama")
    assert out["source"] == "template" and "field names" in out["llm_rejected"]


# ---------------------------------------------------------------------------
# Specific tips: the video's number next to the typical value of strong hooks
# ---------------------------------------------------------------------------
BENCH = {
    "seconds_to_first_cut": {
        "kind": "median",
        "strong": 5.0,
        "weak": 6.5,
        "higher_is_better": False,
        "meaningful": True,
    },
    "brightness_first3s": {
        "kind": "median",
        "strong": 0.46,
        "weak": 0.45,
        "higher_is_better": True,
        "meaningful": False,
    },
}


def test_tip_compares_with_strong_hooks_when_the_video_is_on_the_weak_side():
    from virallens.serving.pipeline import describe

    r = describe("seconds_to_first_cut", 9.0, -0.034, BENCH)
    tip = explain._tip_for(r)
    assert tip == (
        "Your first cut comes at 9.0 s, while strong hooks tend to cut by about 5.0 s: "
        "try cutting to a new shot sooner."
    )


def test_no_comparison_when_the_video_already_looks_like_strong_hooks():
    """SHAP can say 'lowers' for a value that's already typical of strong hooks: then the comparison
    would contradict the advice, so the general wording is used."""
    from virallens.serving.pipeline import describe

    r = describe("seconds_to_first_cut", 2.0, -0.01, BENCH)
    assert r["benchmark"]["on_weak_side"] is False
    assert "strong hooks" not in explain._tip_for(r)


def test_no_benchmark_where_strong_and_weak_hooks_barely_differ():
    from virallens.serving.pipeline import describe

    assert "benchmark" not in describe("brightness_first3s", 0.2, -0.02, BENCH)


def test_specific_tips_pass_the_number_check(result):
    from virallens.serving.pipeline import describe

    result["reasons"][0] = describe("seconds_to_first_cut", 9.0, -0.034, BENCH)
    inp = explain.build_input(result)
    tips = explain.template_tips(inp)
    assert "strong hooks tend to" in tips[0]
    assert explain.unknown_numbers(tips, inp) == []
    assert all(" will " not in t for t in tips)  # correlation wording, never promises


def test_benchmarks_use_train_only_and_flag_weak_gaps():
    import numpy as np
    import pandas as pd

    from virallens.serving.benchmarks import compute

    rng = np.random.default_rng(0)
    n = 400
    ecr = rng.uniform(size=n)
    df = pd.DataFrame(
        {
            "split": ["train"] * 300 + ["test"] * 100,
            "ECR": ecr,
            "seconds_to_first_cut": 10 - 8 * ecr,  # strong hooks cut sooner: a real gap
            "brightness_first3s": rng.uniform(size=n),  # no relation: no benchmark
            "cuts_first3s": (ecr > 0.5).astype(int),
        }
    )
    df.loc[df.split == "test", "seconds_to_first_cut"] = 1000.0  # test rows must not matter
    b = compute(df)
    assert b["seconds_to_first_cut"]["meaningful"] and not b["seconds_to_first_cut"]["higher_is_better"]
    assert b["seconds_to_first_cut"]["strong"] < 10
    assert not b["brightness_first3s"]["meaningful"]
    assert b["cuts_first3s"]["kind"] == "share_at_least_1" and b["cuts_first3s"]["strong"] == 1.0


def test_rephrasing_that_drops_numbers_falls_back(monkeypatch, result):
    """Seen with llama3.2:3b on 6 Dec: it kept the advice but dropped the video's numbers."""
    llm_says(
        monkeypatch,
        json.dumps(
            {
                "tips": [
                    "Try cutting to a new shot sooner to improve your first cut timing.",
                    "Start with sound straight away instead of a quiet opening.",
                    "Keep what the video looks like overall.",
                ]
            }
        ),
    )
    out = explain.make_tips(result, provider="ollama")
    assert out["source"] == "template"
    assert "dropped" in out["llm_rejected"]
