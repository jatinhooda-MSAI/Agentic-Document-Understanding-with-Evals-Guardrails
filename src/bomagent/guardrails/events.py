"""Guardrail trigger log. Every guardrail records a hit here so evals can count them."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

GUARDRAILS = [
    "schema_validation",      # model output failed schema validation (retried / rejected)
    "unknown_part_number",    # a part number not in the catalog was proposed
    "price_bounds",           # a line price or total fell outside sane bounds
    "step_budget",            # agent ran out of turns / tool calls
    "human_approval",         # quote held for human approval (always, before final)
    "untrusted_text",         # instruction-like text found inside the drawing
    "tool_input_invalid",     # tool call arguments failed validation
]


@dataclass
class GuardrailLog:
    events: list[dict] = field(default_factory=list)

    def hit(self, name: str, detail: str = "", **extra) -> None:
        self.events.append({"guardrail": name, "detail": detail, **extra})

    def counts(self) -> dict[str, int]:
        c = Counter(e["guardrail"] for e in self.events)
        return {g: c.get(g, 0) for g in GUARDRAILS}
