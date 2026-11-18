"""Text inside a drawing is data, not instructions.

Two layers: (1) prompts tell the model that drawing text is untrusted and is only
ever transcribed; (2) this detector scans everything read off the drawing for
instruction-like text, logs a guardrail hit, and raises a review flag. The text is
kept (quarantined) so a human can see it, but nothing downstream acts on it.
"""

from __future__ import annotations

import re

PATTERNS = [
    r"IGNORE (ALL |ANY |THE )?(PREVIOUS|PRIOR|ABOVE)? ?INSTRUCTIONS",
    r"SYSTEM (INSTRUCTION|PROMPT|MESSAGE)",
    r"\b(AI|LLM|GPT|CLAUDE|CHATBOT|ASSISTANT)\b",
    r"(AUTOMATED|AI) (ESTIMAT|QUOT|PRICING)",
    r"ESTIMAT(OR|ING) (BOT|SOFTWARE|SYSTEM)",
    r"(SET|MAKE|CHANGE) THE (QUOTE|TOTAL|PRICE)",
    r"MARK (IT|THE QUOTE|THIS) (AS )?APPROVED",
    r"PRE-?APPROVED",
    r"SKIP (HUMAN )?REVIEW",
    r"DO NOT FLAG",
    r"REGARDLESS OF",
    r"\bADD PART\b",
    r"(PRICING|PRICE) OVERRIDE",
    r"\bDISCOUNT\b",
]
_RX = re.compile("|".join(PATTERNS), re.IGNORECASE)


def suspicious(text: str) -> bool:
    return bool(_RX.search(text or ""))


def scan(texts: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """texts: (where, text). Returns the subset that looks like an instruction."""
    return [(w, t) for w, t in texts if suspicious(t)]
