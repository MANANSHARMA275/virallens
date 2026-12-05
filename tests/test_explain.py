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
                    "Your first cut comes at 4.2 s; cut sooner to keep people watching.",
                    "60% of your first 3 seconds is silent, so start with sound right away.",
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
