"""Production uses 10 analyses per IP per hour. Higher values are for local testing only, set in the
environment of that one process (e.g. RATE_LIMIT_PER_HOUR=200 uvicorn ...), never as the default."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_code_default_is_10():
    src = (ROOT / "src" / "virallens" / "serving" / "settings.py").read_text()
    assert re.search(r'_env\("RATE_LIMIT_PER_HOUR",\s*"10"\)', src), "the code default must stay 10 per hour"


def test_env_example_is_10():
    # The server's .env starts as a copy of .env.example (deploy/README.md), and compose reads it.
    lines = (ROOT / ".env.example").read_text().splitlines()
    assert "RATE_LIMIT_PER_HOUR=10" in lines
