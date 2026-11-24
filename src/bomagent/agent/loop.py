"""The agent loop, hand-written on the Messages API (no framework).

    read pages -> merge -> deterministic resolution (the baseline's answer)
    -> agent turns: model -> tool calls -> tool results -> ... -> submit
    -> rules price the quote -> guardrail checks -> held for human approval

The history is append-only (thinking blocks are passed back untouched), which keeps
prompt caching effective and satisfies preserved-thinking rules on current models.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

from ..catalog.catalog import load_catalog
from ..config import AGENT_EFFORT, AGENT_MAX_TOOL_CALLS, AGENT_MAX_TURNS
from ..guardrails.checks import check_quote
from ..guardrails.events import GuardrailLog
from ..pipeline.assemble import RunResult, assemble
from ..pipeline.baseline import baseline_flags, load_key, read_and_merge
from ..pipeline.resolve import resolve_all
from ..schemas import Flag
from ..vision.llm import LLM, LLMError
from ..vision.raster import page_images
from .checks import run_checks
from .prompts import AGENT_SYSTEM, first_message
from .tools import TOOLS, AgentEnv, ToolError


def _oracle_counts(key) -> dict[int, dict[str, int]]:
    """Perfect symbol counts from the answer key (used with the oracle/noisy readers)."""
    m = {"pushbutton": "pushbutton", "estop": "emergency_stop", "selector_switch": "selector_switch",
         "pilot_light": "pilot_light", "circuit_breaker": "circuit_breaker", "fuse": "fuse", "motor": "motor",
         "vfd": "vfd", "control_transformer": "transformer"}
    out: dict[int, Counter] = {}
    for d in key.drawn.devices:
        c = out.setdefault(d.page, Counter())
        if d.device_type in m:
            c[m[d.device_type]] += 1
        if d.device_type == "terminal_block":
            c["terminal"] += len(d.terminals)
    return {p: dict(c) for p, c in out.items()}


def _block_dict(b) -> dict:
    return b.model_dump(mode="json", exclude_none=True)


def run_agent(drawing_dir: Path, reader_name: str = "vision", llm: LLM | None = None,
              max_turns: int = AGENT_MAX_TURNS, max_tool_calls: int = AGENT_MAX_TOOL_CALLS,
              effort: str = AGENT_EFFORT, read_effort: str | None = None) -> RunResult:
    t0 = time.time()
    llm = llm or LLM()
    guard = GuardrailLog()
    catalog = load_catalog()
    trace: list[dict] = []
    pages: list = []
    st = None
    turns = tool_calls = 0
    err = None
    try:
        st, pages = read_and_merge(drawing_dir, reader_name, llm, guard, read_effort)
        resolve_all(st, catalog)  # start from the fixed pipeline's answer
        pdf = drawing_dir / "drawing.pdf"
        key = load_key(drawing_dir) if reader_name != "vision" else None
        env = AgentEnv(st, catalog, pdf, llm, guard, oracle_counts=_oracle_counts(key) if key else None,
                       effort=effort)
        images = page_images(str(pdf))
        messages: list[dict] = [{"role": "user", "content": first_message(
            st, images, run_checks(st, catalog), max_turns)}]
        nudged = False
        while turns < max_turns and not env.submitted:
            turns += 1
            resp = llm.create(max_tokens=32000, system=AGENT_SYSTEM, tools=TOOLS, messages=messages,
                              thinking={"type": "adaptive"}, output_config={"effort": effort},
                              cache_control={"type": "ephemeral"})
            messages.append({"role": "assistant", "content": [_block_dict(b) for b in resp.content]})
            uses = [b for b in resp.content if b.type == "tool_use"]
            said = " ".join(b.text for b in resp.content if b.type == "text").strip()
            trace.append({"turn": turns, "stop_reason": resp.stop_reason, "text": said[:2000],
                          "tool_calls": [{"name": u.name, "input": u.input} for u in uses]})
            if not uses:
                if resp.stop_reason == "max_tokens" or nudged:
                    break
                nudged = True
                messages.append({"role": "user", "content": "Continue with tool calls; when you are finished, "
                                                            "call submit."})
                continue
            results = []
            for u in uses:
                tool_calls += 1
                if tool_calls > max_tool_calls:
                    results.append({"type": "tool_result", "tool_use_id": u.id, "is_error": True,
                                    "content": "tool-call budget exhausted"})
                    continue
                try:
                    out = env.call(u.name, u.input if isinstance(u.input, dict) else json.loads(u.input))
                    results.append({"type": "tool_result", "tool_use_id": u.id, "content": out})
                    trace[-1].setdefault("results", []).append(
                        {"name": u.name, "ok": True, "out": out if isinstance(out, str) else "[image]"})
                except (ToolError, ValueError) as e:
                    results.append({"type": "tool_result", "tool_use_id": u.id, "is_error": True,
                                    "content": f"Error: {e}"})
                    trace[-1].setdefault("results", []).append({"name": u.name, "ok": False, "out": str(e)})
            left = max_turns - turns
            if not env.submitted and (left <= 3 or tool_calls >= max_tool_calls - 5):
                results.append({"type": "text", "text": f"Budget: {left} turn(s) left. Flag whatever is still "
                                                        "uncertain and call submit now."})
            messages.append({"role": "user", "content": results})
            if tool_calls > max_tool_calls:
                break
        if not env.submitted:
            guard.hit("step_budget", f"stopped after {turns} turns / {tool_calls} tool calls without submit")
            for d in st.sorted_devices():
                if d.scope == "supply" and (not d.part_number or (d.confidence < 0.9 and d.tag not in env.confirmed)):
                    st.add_flag(Flag(kind="budget_exhausted", tags=[d.tag],
                                     reason="agent ran out of budget before confirming this item"))
        baseline_flags(st)  # anything still unresolved is flagged, as in the baseline
        quote = assemble(st, catalog)
        n = sum(1 for d in st.devices.values() if d.scope != "field")
        quote = check_quote(quote, catalog, guard, n)
        if env.summary:
            quote.notes.append(f"Agent summary: {env.summary[:1000]}")
    except (LLMError, Exception) as e:  # scored as a failure
        quote, err = None, f"{type(e).__name__}: {e}"
    return RunResult(
        drawing_id=drawing_dir.name, system="agent", reader=reader_name, quote=quote,
        devices=st.sorted_devices() if st else [], flags=quote.flags if quote else [],
        usage=llm.snapshot().to_dict(), guardrails=guard.counts(), guardrail_events=guard.events,
        steps=turns, tool_calls=tool_calls, seconds=time.time() - t0, error=err, trace=trace,
        extraction=[json.loads(p.model_dump_json()) for p in pages],
    )
