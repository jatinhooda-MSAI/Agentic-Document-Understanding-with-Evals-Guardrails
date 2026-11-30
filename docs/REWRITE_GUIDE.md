# Second pass: rewriting the agent loop, eval runner and guardrails by hand

These three parts are kept small and behind clear interfaces, so you can delete them and write them
again while everything else keeps working. The tests define each contract. Rewrite one part at a time
and run `pytest` after each.

## 1. Agent loop: `src/bomagent/agent/loop.py`

**Contract.** `run_agent(drawing_dir, reader_name, llm=None, max_turns=..., max_tool_calls=..., effort=...)
-> RunResult`. It must:

- read and merge pages, then run `resolve_all`, so it starts from the baseline's answer;
- send `AGENT_SYSTEM`, `TOOLS` and `first_message(...)`, then loop: call the model, append the assistant
  content **unchanged**, execute every `tool_use` through `AgentEnv.call`, and append **all** results in
  one user message;
- return tool failures as `{"type": "tool_result", "is_error": true}`, never raise them;
- stop on `env.submitted`, on the budget, or when the model stops calling tools (nudge once first);
- on budget exhaustion, log `step_budget` and flag the open items;
- finish with `baseline_flags`, `assemble`, and `check_quote`.

**Tests that pin it:** `tests/test_agent_loop.py` covers append-only history, `is_error` results, image
results from zoom, the budget stop, and invalid tool input.

**Worth learning while you rewrite:**

- why parallel tool results must go in one message;
- what `stop_reason` values mean (`tool_use`, `end_turn`, `max_tokens`, `refusal`);
- how prompt caching depends on an unchanged prefix (watch `cache_read_input_tokens` in `.cache/llm`
  records);
- why thinking blocks are passed back untouched.

## 2. Eval runner: `src/bomagent/evals/run.py` (and `metrics.py` if you want)

**Contract.** For each drawing folder in a split, run a system, save `result.json`, `score.json` and
`trace.jsonl` under `results/runs/<run_name>/<drawing>/`, then write `summary.json` with `aggregate` and
`per_drawing`. `report.py` reads only `summary.json`.

**Tests that pin it:** `tests/test_metrics.py` covers a perfect run scoring 100%, a wrong part being
counted as an unflagged error, injection detection, and spec-level scoring for real drawings.

**Worth learning while you rewrite:**

- separating perception error from reasoning error (oracle vs noisy vs vision readers);
- per-slice reporting (hard cases);
- why a failed drawing is scored as a failure instead of skipped;
- how caching makes reruns reproducible.

## 3. Guardrails: `src/bomagent/guardrails/`

**Contract.**

- `GuardrailLog.hit(name, detail)` records every trigger, using the names in `GUARDRAILS`.
- `check_quote(quote, catalog, guard, n_devices)` removes non-catalog lines, enforces price bounds, and
  always holds the quote (`draft` / `needs_review`). `approve(quote, name)` is the only path to
  `approved`.
- `untrusted.suspicious(text)` detects instruction-like drawing text. `pipeline/state.merge` uses it to
  quarantine and flag that text.

**Tests that pin it:** `tests/test_pipeline.py`, plus the unknown-part and invalid-input checks in
`tests/test_agent_loop.py`.

**Worth learning while you rewrite:** defense in depth. The prompt tells the model to treat drawing text
as data, the detector flags it, and the architecture leaves nothing for an injection to set, because
prices and approval are never model outputs. Then measure each layer on the adversarial split.
