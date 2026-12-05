"""Three short, specific tips from an analysis result, written by an LLM or by rules.

    from virallens.serving.explain import make_tips
    make_tips(result)  -> {"tips": [3 strings], "source": "llm:ollama/llama3.2:3b" | "template", ...}

Providers (LLM_PROVIDER in .env):
    ollama    a small local model through Ollama (default; free, private, no key)
    api       any OpenAI-compatible chat API (LLM_API_URL, LLM_API_KEY, LLM_API_MODEL)
    template  no LLM: rule-based tips

Safety net, so the app always works and never makes things up:
1. The LLM sees only the compact input JSON (numbers + plain-word reasons), never a video or other people's data.
2. Its answer must parse as JSON into exactly 3 tips (Pydantic validation).
3. Number check: every number in the tips must appear in the input JSON. An LLM that invents
   "posts with 3 hashtags get 40% more views" fails this check.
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


# ---------------------------------------------------------------------------
# Rule-based template (always available)
# ---------------------------------------------------------------------------
ADVICE = {  # what to try when this reason LOWERS the hook
    "Time to the first cut": "cut to a new shot sooner",
    "Cuts in the first 3 seconds": "add a cut or a change of shot inside the first 3 seconds",
    "Silence in the first 3 seconds": "start with sound straight away instead of a quiet opening",
    "Loudness in the first 3 seconds": "make the opening seconds louder and clearer",
    "Loudness of the start vs the rest": "make the opening at least as loud as the rest",
    "Movement in the first 3 seconds": "open on movement rather than a still shot",
    "Brightness in the first 3 seconds": "brighten the opening shot",
    "Having a title": "add a short title that says what happens",
    "Having a description": "add a one-line description",
    "What your title and description are about": "make the title say plainly what the viewer will see",
    "What the video looks like overall": "open on your most striking image",
    "Video length": "try a tighter edit",
    "Hashtags": "use a few relevant hashtags rather than many or none",
}


def template_tips(inp: dict) -> list[str]:
    reasons = inp["reasons"]
    down = [r for r in reasons if r["direction"] == "lowers"]
    up = [r for r in reasons if r["direction"] == "raises"]
    tips = []
    for r in down[:2]:
        val = f" ({r['value']})" if r["value"] else ""
        advice = ADVICE.get(r["label"], "look again at this part of the opening")
        tips.append(
            f"{r['label']}{val} lowers your predicted hook by about {abs(r['effect_points'])} points: {advice}."
        )
    if up:
        r = up[0]
        val = f" ({r['value']})" if r["value"] else ""
        tips.append(
            f"Keep {r['label'][0].lower() + r['label'][1:]}{val}: it raises your predicted hook by about "
            f"{r['effect_points']} points."
        )
    if len(tips) < 3:
        tips.append(
            f"Your 80% range is {inp['range_low']} to {inp['range_high']}, so the model is unsure: "
            f"try two openings with Compare before posting."
        )
    if len(tips) < 3:
        tips.append(f"Most viewers decide in the first {inp['hook_seconds']} seconds, so put your best moment there.")
    return tips[:3]


# ---------------------------------------------------------------------------
# LLM providers
# ---------------------------------------------------------------------------
SYSTEM = (
    "You coach short-video creators. You get a JSON analysis of one video's opening (its 'hook'). "
    "Write exactly 3 tips, each ONE short sentence in simple English, each tied to a specific reason or "
    "stat from the JSON. Use only numbers that appear in the JSON; never invent numbers, studies or "
    "platform facts. The score is for Snapchat Spotlight-style videos; don't mention other platforms. "
    "Write for a creator: no JSON field names, no brackets with numbers at the end. "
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
            if not bad and not jargon:
                return {"tips": tips, "source": source}
            why = f"numbers not in the input: {bad}" if bad else f"field names in the tips: {len(jargon)}"
            rejected = tips
        except (httpx.HTTPError, ValidationError, ValueError, KeyError, RuntimeError) as e:
            why = f"{type(e).__name__}: {str(e)[:120]}"
        log.warning("LLM tips rejected (%s): using the template", why)
    out = {"tips": template_tips(inp), "source": "template"}
    if why:
        out.update(llm_rejected=why, rejected_tips=rejected)
    return out
