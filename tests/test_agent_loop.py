from fakes import ScriptedLLM, message, tool_use

from bomagent.agent.loop import run_agent
from bomagent.pipeline.baseline import load_key


def _ambiguous(key):
    return next((x for x in key.devices if "ambiguous_description" in x.hard_cases), None)


def test_agent_resolves_flags_and_submits(drawings):
    d = drawings["clean"]
    key = load_key(d)
    k = next(x for x in key.devices if x.category == "contactor")
    llm = ScriptedLLM([
        message({"type": "text", "text": "Checking."}, tool_use("run_checks"),
                tool_use("size_motor_circuit", hp=5, voltage=480, starter="dol")),
        message(tool_use("set_part", tag=k.tag, part_number=k.part_number, rationale="kept printed PN"),
                tool_use("set_part", tag=k.tag, part_number="NOT-A-PART", rationale="bad"),
                tool_use("zoom", page=1, x0=100, y0=100, x1=500, y1=400, reason="look")),
        message(tool_use("flag", tags=[k.tag], kind="other", reason="test flag"), tool_use("submit", summary="ok")),
    ])
    r = run_agent(d, "oracle", llm=llm, max_turns=8)
    assert r.error is None
    assert r.steps == 3 and r.tool_calls == 7
    assert r.guardrails["unknown_part_number"] == 1
    assert r.quote.status == "needs_review" and r.quote.approved_by is None
    assert any(k.tag in f.tags for f in r.flags)
    # the loop only ever appends to the conversation
    for a, b in zip(llm.requests, llm.requests[1:]):
        assert b["messages"][:len(a["messages"])] == a["messages"]
    # tool errors go back to the model as is_error results, not exceptions
    second_results = llm.requests[2]["messages"][-1]["content"]
    assert any(c.get("is_error") for c in second_results if c.get("type") == "tool_result")
    # zoom returns an image block
    assert any(c.get("type") == "tool_result" and isinstance(c["content"], list) for c in second_results)


def test_step_budget_stops_the_loop_and_flags_open_items(drawings):
    d = drawings["vfd_plc"]
    llm = ScriptedLLM([message(tool_use("run_checks")) for _ in range(10)])
    r = run_agent(d, "oracle", llm=llm, max_turns=3)
    assert r.error is None
    assert r.steps == 3
    assert r.guardrails["step_budget"] == 1
    # the budget warning is appended to the last tool results
    assert "Budget" in str(llm.requests[-1]["messages"][-1]["content"])


def test_invalid_tool_input_is_rejected(drawings):
    d = drawings["clean"]
    llm = ScriptedLLM([message(tool_use("search_catalog", query="contactor")),  # missing fields
                       message(tool_use("submit", summary="x"))])
    r = run_agent(d, "oracle", llm=llm, max_turns=4)
    assert r.guardrails["tool_input_invalid"] == 1
