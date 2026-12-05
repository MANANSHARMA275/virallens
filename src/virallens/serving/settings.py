"""Every setting the app reads, in one place. Values come from environment variables (or a .env file),
with defaults that work for local development. See .env.example for the full list.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _load_dotenv() -> None:
    """Read KEY=VALUE lines from .env into the environment (without overriding real env variables).
    A tiny reader instead of a library: the format we need is that simple."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    # Storage and queue
    database_url: str = _env("DATABASE_URL", f"sqlite:///{ROOT / 'data' / 'jobs.sqlite'}")
    redis_url: str = _env("REDIS_URL", "redis://localhost:6379/0")
    upload_dir: Path = Path(_env("UPLOAD_DIR", str(ROOT / "data" / "uploads")))
    celery_eager: bool = _env("CELERY_EAGER", "0") == "1"  # run tasks inline (tests, no Redis needed)

    # Upload rules (product rules: mp4/mov, at most 100 MB, 5-90 seconds)
    max_upload_mb: int = int(_env("MAX_UPLOAD_MB", "100"))
    min_seconds: float = float(_env("MIN_VIDEO_SECONDS", "5"))
    max_seconds: float = float(_env("MAX_VIDEO_SECONDS", "90"))
    # Abuse protection: analyses per client IP per hour (a compare counts as 2), and how old a leftover
    # upload may get before the cleanup deletes it (normally the worker deletes it right after the job).
    rate_limit_per_hour: int = int(_env("RATE_LIMIT_PER_HOUR", "10"))
    upload_max_age_s: int = int(_env("UPLOAD_MAX_AGE_SECONDS", "3600"))
    # Trained bundle (same variable the worker's pipeline reads); the API only checks that it exists.
    model_dir: Path = Path(_env("VIRALLENS_MODEL_DIR", str(ROOT / "models" / "serving")))

    # Which web pages may call the API from a browser (CORS)
    web_origins: list[str] = field(
        default_factory=lambda: [
            o.strip() for o in _env("WEB_ORIGINS", "http://localhost:3000").split(",") if o.strip()
        ]
    )

    # Tips: "template" (default: rule-based, the deployed setting), "ollama" (a local LLM rephrases the
    # rule-based tips) or "api" (any OpenAI-compatible chat API rephrases them)
    llm_provider: str = _env("LLM_PROVIDER", "template")
    ollama_url: str = _env("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = _env("OLLAMA_MODEL", "llama3.2:3b")
    llm_api_url: str = _env("LLM_API_URL", "")
    llm_api_key: str = _env("LLM_API_KEY", "")
    llm_api_model: str = _env("LLM_API_MODEL", "")
    llm_timeout_s: float = float(_env("LLM_TIMEOUT_SECONDS", "60"))


settings = Settings()
