"""The fixed pipeline the agent has to beat.

read pages -> merge -> deterministic resolution -> rules -> quote.
No context, no re-reading, no verification. Unresolved items are dropped and flagged.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from ..catalog.catalog import load_catalog
from ..guardrails.checks import check_quote
from ..guardrails.events import GuardrailLog
from ..schemas import AnswerKey, Flag
from ..vision.llm import LLM
from ..vision.reader import get_reader
from .assemble import RunResult, assemble
from .resolve import resolve_all
from .state import DrawingState, merge


def load_key(drawing_dir: Path) -> AnswerKey | None:
    p = drawing_dir / "answer_key.json"
    return AnswerKey.model_validate_json(p.read_text()) if p.exists() else None


def read_and_merge(drawing_dir: Path, reader_name: str, llm: LLM, guard: GuardrailLog,
                   read_effort: str | None = None):
    key = load_key(drawing_dir)
    reader = get_reader(reader_name, llm, guard, read_effort)
    pages = reader.read(drawing_dir / "drawing.pdf", key)
    st = merge(pages, drawing_dir.name, guard)
    return st, pages


def baseline_flags(st: DrawingState) -> None:
    for d in st.sorted_devices():
        if d.scope == "supply" and d.part_number is None:  # deleted / by-others items are not quoted
            st.add_flag(Flag(kind="unresolved", tags=[d.tag], reason="no catalog match; left out of the quote"))


def run_baseline(drawing_dir: Path, reader_name: str = "vision", llm: LLM | None = None,
                 read_effort: str | None = None) -> RunResult:
    t0 = time.time()
    llm = llm or LLM()
    guard = GuardrailLog()
    catalog = load_catalog()
    try:
        st, pages = read_and_merge(drawing_dir, reader_name, llm, guard, read_effort)
        resolve_all(st, catalog)
        baseline_flags(st)
        quote = assemble(st, catalog)
        n = sum(1 for d in st.devices.values() if d.scope != "field")
        quote = check_quote(quote, catalog, guard, n)
        err = None
    except Exception as e:  # a failed drawing is scored as a failure, not skipped
        st, pages, quote, err = None, [], None, f"{type(e).__name__}: {e}"
    return RunResult(
        drawing_id=drawing_dir.name, system="baseline", reader=reader_name, quote=quote,
        devices=st.sorted_devices() if st else [], flags=quote.flags if quote else [],
        usage=llm.snapshot().to_dict(), guardrails=guard.counts(), guardrail_events=guard.events,
        steps=0, tool_calls=0, seconds=time.time() - t0, error=err,
        extraction=[json.loads(p.model_dump_json()) for p in pages],
    )
