"""Paths, model choice and prices. Everything configurable lives here."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
CATALOG_PATH = DATA / "catalog" / "catalog.json"
SYNTHETIC_DIR = DATA / "synthetic"
REAL_DIR = DATA / "real"
RESULTS_DIR = ROOT / "results"
CACHE_DIR = ROOT / ".cache" / "llm"


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if v.strip() and k.strip() not in os.environ:
            os.environ[k.strip()] = v.strip()


_load_dotenv()

MODEL = os.environ.get("BOMAGENT_MODEL", "claude-sonnet-5-5")
BASE_URL = os.environ.get("BOMAGENT_ANTHROPIC_BASE_URL", "https://api.anthropic.com")
READ_EFFORT = os.environ.get("BOMAGENT_READ_EFFORT", "medium")
AGENT_EFFORT = os.environ.get("BOMAGENT_AGENT_EFFORT", "medium")
SUITE = os.environ.get("BOMAGENT_SUITE", "v2")  # synthetic dataset version: v1 (original) or v2 (harder)


def model_tag(model: str, effort: str) -> str:
    """Short run-name label, e.g. claude-sonnet-5-5 + medium -> sonnet55-medium."""
    short = model.replace("claude-", "").replace("-", "")
    return f"{short}-{effort}"


USE_FALLBACKS = os.environ.get("BOMAGENT_FALLBACKS", "1") == "1"

# Images: high-resolution Claude models accept up to 2576 px on the long edge.
MAX_IMAGE_EDGE_PX = 2576
ZOOM_MAX_DPI = 400

# USD per million tokens (Claude API list prices, cached Nov 2026).
PRICES = {
    "claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_write": 5.00, "cache_read": 0.20},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_write": 2.50, "cache_read": 0.10},
    # Haiku 5.5 has two rate cards: prompts up to 100K tokens, and longer prompts.
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_write": 0.125, "cache_read": 0.01,
                         "long_threshold": 100_000,
                         "long": {"input": 0.50, "output": 2.50, "cache_write": 0.625, "cache_read": 0.05}},
    "claude-opus-5": {"input": 5.00, "output": 25.00, "cache_write": 6.25, "cache_read": 0.50},
    "claude-fable-5-2": {"input": 8.00, "output": 40.00, "cache_write": 10.00, "cache_read": 0.20},
}

# Agent limits (guardrail: step budget)
AGENT_MAX_TURNS = int(os.environ.get("BOMAGENT_MAX_TURNS", "40"))
AGENT_MAX_TOOL_CALLS = int(os.environ.get("BOMAGENT_MAX_TOOL_CALLS", "80"))
