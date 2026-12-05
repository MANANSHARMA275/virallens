"""Three short, specific tips from an analysis result: rule-based, optionally rephrased by an LLM.

    from virallens.serving.explain import make_tips
    make_tips(result)  -> {"tips": [3 strings], "source": "llm:ollama/llama3.2:3b" | "template", ...}

Providers (LLM_PROVIDER in .env):
    template  rule-based tips, no LLM (default; what the server uses)
    ollama    a small local model through Ollama rephrases the rule-based tips (free, private, no key)
    api       any OpenAI-compatible chat API rephrases them (LLM_API_URL, LLM_API_KEY, LLM_API_MODEL)

The rules write the tips (each tied to one top reason, with the video's number and the typical value of
strong hooks). An LLM, if enabled, may only rephrase them. The deployed default is `template` (rules only).

Safety net, so the app always works and never makes things up:
1. The LLM sees only the compact input JSON (numbers, plain-word reasons, the rule-based tips), never a video
   or other people's data.
2. Its answer must parse as JSON into exactly 3 tips (Pydantic validation).
3. Number checks: every number in the tips must appear in the input JSON (an LLM that invents
   "posts with 3 hashtags get 40% more views" fails), and every number of the rule-based tips must survive
   the rephrasing (an LLM that drops "19.7 s ... 5.0 s" and keeps only "cut sooner" fails). An LLM can still
   garble the meaning while keeping the numbers (seen: "... to lower your predicted hook"), which no simple
   check catches: that's why the server uses the rule-based tips (`template`) by default.
4. Any failure (no Ollama running, timeout, bad JSON, invented number) -> the rule-based template.
"""

from __future__ import annotations

import json
import logging
import re

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

from virallens.serving.settings import settings

log = logging.getLogger(__name__)
HOOK_SECONDS = 3
NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?")


class LLMTips(BaseModel):
    tips: list[str] = Field(min_length=3, max_length=3)

    @field_validator("tips")
    @classmethod
    def short_and_real(cls, tips: list[str]) -> list[str]:
        tips = [t.strip() for t in tips]
        if any(not 15 <= len(t) <= 240 for t in tips):
            raise ValueError("each tip must be one short sentence (15-240 characters)")
        return tips


# ---------------------------------------------------------------------------
# Input: what the LLM is allowed to know
# ---------------------------------------------------------------------------
def build_input(result: dict) -> dict:
    """The LLM's whole world: numbers, plain-word reasons and the rule-based draft tips to rephrase."""
    sim = result.get("similar", [])
    deciles = sorted(s["hook_decile"] for s in sim)
    return {
        "hook_percentile": result["hook_percentile"],
        "range_low": result["range"]["low"],
        "range_high": result["range"]["high"],
        "range_level_percent": result["range"]["level"],
        "hook_seconds": HOOK_SECONDS,
        "reasons": [
            {
                "label": r["label"],
                "value": r["value"],
                "effect_points": r["effect_points"],
                "direction": "raises" if r["direction"] == "up" else "lowers",
                **({"typical_for_strong_hooks": r["benchmark"]["strong"]} if r.get("benchmark") else {}),
            }
            for r in result["reasons"]
        ],
        "video": result["video"],
        "similar_videos": {
            "count": len(sim),
            "median_hook_decile": deciles[len(deciles) // 2] if deciles else None,
            "with_audio": sum(s["has_audio"] for s in sim),
            "median_cuts_first3s": sorted(s["cuts_first3s"] for s in sim)[len(sim) // 2] if sim else None,
        },
        # The LLM only rephrases these; it never writes advice of its own.
        "tips_to_rephrase": draft_tips(result),
    }


# ---------------------------------------------------------------------------
# The number check
# ---------------------------------------------------------------------------
def numbers_in(obj) -> set[float]:
    """Every number inside a JSON-like object, including numbers written inside strings ('2.4 s')."""
    found: set[float] = set()
    if isinstance(obj, bool):
        return found
    if isinstance(obj, int | float):
        found.add(float(obj))
    elif isinstance(obj, str):
        found |= {float(m) for m in NUMBER.findall(obj)}
    elif isinstance(obj, dict):
        for v in obj.values():
            found |= numbers_in(v)
    elif isinstance(obj, list):
        for v in obj:
            found |= numbers_in(v)
    return found


def allowed_numbers(inp: dict) -> set[float]:
    """Input numbers plus their everyday roundings (3.1 -> 3), signs dropped, and 0-1 shares as percents."""
    out = set()
    for n in numbers_in(inp):
        for v in (n, abs(n)):
            out |= {v, round(v), round(v, 1)}
            if 0 < v <= 1:
                out |= {round(v * 100), round(v * 100, 1)}
    out |= {1.0, 10.0}  # "1 of 10", "out of 10" for deciles
    return out


def unknown_numbers(tips: list[str], inp: dict) -> list[float]:
    allowed = allowed_numbers(inp)
    return [float(n) for t in tips for n in NUMBER.findall(t) if float(n) not in allowed]


def dropped_numbers(tips: list[str], drafts: list[str]) -> list[float]:
    """Numbers in the rule-based tips that the rephrased tips lost (sign ignored).

    The LLM may only rephrase. Seen on 6 Dec with llama3.2:3b: it turned "Your first cut comes at 19.7 s, while
    strong hooks tend to cut by about 5.0 s: ..." into "Try cutting to a new shot sooner": the specific part
    is gone. Losing a number = not a rephrase -> the rule-based tips are used."""
    kept = {abs(float(n)) for t in tips for n in NUMBER.findall(t)}
    return [float(n) for d in drafts for n in NUMBER.findall(d) if abs(float(n)) not in kept]


# ---------------------------------------------------------------------------
# Rule-based tips (always available; the deployed default)
# ---------------------------------------------------------------------------
# Each tip is tied to one of the video's top reasons. Where strong and weak hooks really differ on that
# feature (serving/benchmarks.py, TRAIN split), the tip gives the video's own number and the typical value
# for strong hooks. Wording: "tend to" and "try", never "will": it's a correlation in the data, not a cause.
ADVICE = {  # feature -> what to try when it LOWERS the hook
    "seconds_to_first_cut": "try cutting to a new shot sooner",
    "cuts_first3s": "try a cut or a change of shot inside the first 3 seconds",
    "cuts_per_min": "try a faster edit with more changes of shot",
    "silence_share_first3s": "try starting with sound straight away",
    "loudness_db_first3s": "try making the opening louder and clearer",
    "loudness_jump_db": "try an opening at least as loud as the rest",
    "motion_first3s": "try opening on movement rather than a still shot",
    "brightness_first3s": "try a brighter opening shot",
    "has_title": "try a short title that says what happens",
    "has_description": "try adding a one-line description",
    "text_score": "try a title that says plainly what the viewer will see",
    "clip_pc": "try opening on your most striking image",
    "duration_s": "try a tighter edit",
    "hashtag_count": "try a few relevant hashtags rather than many or none",
}
# feature -> (the video's own number, what strong hooks tend to have). {you}/{strong}/{weak} are filled in.
COMPARE = {
    "seconds_to_first_cut": ("your first cut comes at {you}", "strong hooks tend to cut by about {strong}"),
    "cuts_per_min": ("your edit runs at {you}", "strong hooks tend to run at about {strong}"),
    "loudness_db_first3s": ("your opening is at {you}", "strong hooks tend to open at about {strong}"),
    "silence_share_first3s": (
        "your first 3 seconds are {you} silent",
        "strong hooks tend to be only about {strong} silent there",
    ),
    "text_score": (
        "your title and description score {you}",
        "those of strong hooks tend to score about {strong}",
    ),
    "cuts_first3s": (
        "you have {you} cuts in the first 3 seconds",
        "{strong} of strong hooks have at least one, against {weak} of weak hooks",
    ),
}


def _compare(r: dict) -> tuple[str, str] | None:
    b = r.get("benchmark")
    if not b or r["feature"] not in COMPARE:
        return None
    you, strong = COMPARE[r["feature"]]
    return you.format(you=r["value"]), strong.format(strong=b["strong"], weak=b["weak"])


def _tip_for(r: dict) -> str:
    """One tip for one reason: the specific comparison when it makes sense, otherwise the general wording."""
    pair = _compare(r)
    val = f" ({r['value']})" if r["value"] else ""
    if r["direction"] == "down":
        advice = ADVICE.get(r["feature"], "try looking again at this part of the opening")
        if pair and r["benchmark"]["on_weak_side"]:
            you, strong = pair
            return f"{you[0].upper() + you[1:]}, while {strong}: {advice}."
        return f"{r['label']}{val} lowers your predicted hook by about {abs(r['effect_points'])} points: {advice}."
    if pair and not r["benchmark"]["on_weak_side"]:
        you, strong = pair
        return f"Good sign: {you}, and {strong}."
    label = r["label"][0].lower() + r["label"][1:]
    return f"Keep {label}{val}: it raises your predicted hook by about {r['effect_points']} points."


def draft_tips(result: dict) -> list[str]:
    """3 rule-based tips, one per top reason: first the reasons that LOWER the hook (the ones worth changing),
    biggest first; then, if fewer than 3, the ones that raise it (what to keep)."""
    reasons = result["reasons"]  # already sorted by size of effect
    down = [r for r in reasons if r["direction"] == "down"]
    up = [r for r in reasons if r["direction"] == "up"]
    tips = [_tip_for(r) for r in (down + up)[:3]]
    rng = result["range"]
    if len(tips) < 3:
        tips.append(
            f"Your 80% range is {rng['low']} to {rng['high']}, so the model is unsure: "
            f"try two openings with Compare before posting."
        )
    if len(tips) < 3:
        tips.append(
            f"Many viewers swipe away in the first seconds, so try putting your best moment "
            f"in the first {HOOK_SECONDS} seconds."
        )
    return tips[:3]


def template_tips(inp: dict) -> list[str]:
    """The rule-based tips (already inside the LLM input, so the number check covers them too)."""
    return inp["tips_to_rephrase"]


# ---------------------------------------------------------------------------
# LLM providers
# ---------------------------------------------------------------------------
SYSTEM = (
    "You edit tips for short-video creators. The JSON describes one video's opening (its 'hook') and has "
    "3 finished tips in 'tips_to_rephrase'. Rephrase each of those 3 tips as ONE short, friendly sentence in "
    "simple English. Keep each tip's meaning and its numbers exactly; do not add new advice, numbers, studies "
    "or platform facts. Keep words like 'tend to' and 'try': these are patterns in the data, not promises. "
    "No JSON field names, no brackets. "
    'Answer only with JSON: {"tips": ["...", "...", "..."]}'
)


def _ollama(inp: dict) -> tuple[str, str]:
    r = httpx.post(
        f"{settings.ollama_url}/api/chat",
        timeout=settings.llm_timeout_s,
        json={
            "model": settings.ollama_model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.2},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(inp)}],
        },
    )
    r.raise_for_status()
    return r.json()["message"]["content"], f"llm:ollama/{settings.ollama_model}"


def _api(inp: dict) -> tuple[str, str]:
    if not (settings.llm_api_url and settings.llm_api_key and settings.llm_api_model):
        raise RuntimeError("LLM_API_URL, LLM_API_KEY and LLM_API_MODEL must all be set")
    r = httpx.post(
        f"{settings.llm_api_url.rstrip('/')}/chat/completions",
        timeout=settings.llm_timeout_s,
        headers={"Authorization": f"Bearer {settings.llm_api_key}"},
        json={
            "model": settings.llm_api_model,
            "temperature": 0.2,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(inp)}],
        },
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"], f"llm:api/{settings.llm_api_model}"


PROVIDERS = {"ollama": _ollama, "api": _api}


def parse_tips(text: str) -> list[str]:
    """The LLM's text -> 3 validated tips. Tolerates text around the JSON object."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the answer")
    return LLMTips.model_validate_json(text[start : end + 1]).tips


JARGON = re.compile(r"\b\w+_\w+\b|[{}\[\]]")  # a field name (effect_points) or JSON brackets in a tip


def jargon_in(tips: list[str]) -> list[str]:
    """Tips that leak the input's field names or JSON syntax (seen 5 Dec: '... (effect_points: 27.9)')."""
    return [t for t in tips if JARGON.search(t)]


def make_tips(result: dict, provider: str | None = None) -> dict:
    """{"tips": [3], "source": ...}. When an LLM answer is rejected, also "llm_rejected" (why) and
    "rejected_tips" (what it said), so the evaluation can see what the safety net caught."""
    inp = build_input(result)
    provider = provider or settings.llm_provider
    call = PROVIDERS.get(provider)
    why, rejected = None, None
    if call is not None:
        try:
            text, source = call(inp)
            tips = parse_tips(text)
            bad, jargon = unknown_numbers(tips, inp), jargon_in(tips)
            lost = dropped_numbers(tips, inp["tips_to_rephrase"])
            if not bad and not jargon and not lost:
                return {"tips": tips, "source": source}
            if bad:
                why = f"numbers not in the input: {bad}"
            elif jargon:
                why = f"field names in the tips: {len(jargon)}"
            else:
                why = f"numbers of the rule-based tips dropped: {lost}"
            rejected = tips
        except (httpx.HTTPError, ValidationError, ValueError, KeyError, RuntimeError) as e:
            why = f"{type(e).__name__}: {str(e)[:120]}"
        log.warning("LLM tips rejected (%s): using the template", why)
    out = {"tips": template_tips(inp), "source": "template"}
    if why:
        out.update(llm_rejected=why, rejected_tips=rejected)
    return out
