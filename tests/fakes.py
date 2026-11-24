"""A scripted stand-in for the Claude client, so the agent loop can be tested offline."""

from __future__ import annotations

import copy
import itertools

from anthropic.types.beta import BetaMessage

from bomagent.vision.llm import Usage

_ids = itertools.count(1)


def tool_use(name: str, **inp) -> dict:
    return {"type": "tool_use", "id": f"toolu_{next(_ids):04d}", "name": name, "input": inp}


def message(*blocks: dict, stop: str | None = None) -> BetaMessage:
    stop = stop or ("tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn")
    return BetaMessage.model_validate({
        "id": f"msg_{next(_ids)}", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "content": list(blocks), "stop_reason": stop, "stop_sequence": None,
        "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_creation_input_tokens": 0,
                  "cache_read_input_tokens": 0},
    })


class ScriptedLLM:
    """Returns pre-baked responses in order and records every request."""

    def __init__(self, script):
        self.script = list(script)
        self.requests: list[dict] = []
        self.usage = Usage()

    def create(self, **params):
        self.requests.append(copy.deepcopy(params))  # snapshot: the loop keeps appending to its list
        step = self.script.pop(0) if self.script else message({"type": "text", "text": "done"})
        msg = step(params) if callable(step) else step
        self.usage.add(Usage(calls=1, input_tokens=1000, output_tokens=200))
        return msg

    def snapshot(self) -> Usage:
        u = Usage()
        u.add(self.usage)
        return u
