"""Drawing state -> priced quote (via the deterministic rules), plus a run record."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from ..catalog.catalog import Catalog
from ..rules.quote import QuoteDevice, build_quote
from ..rules.wiring import NodeIn
from ..schemas import Flag, Quote, WorkingDevice
from .resolve import part_category
from .state import DrawingState

DC_WIRE_NAMES = {"+24", "0V", "24V", "+24V", "0VDC", "24VDC", "COM"}
DC_CATEGORIES = {"plc_cpu", "plc_io_module", "ethernet_switch"}


def wire_gauge(st: DrawingState, wn: str, tags: list[str], gauge: str | None) -> str:
    if gauge:
        return gauge
    if wn.upper() in DC_WIRE_NAMES:
        return st.control_dc_gauge
    for t in tags:
        d = st.devices.get(t.split("-")[0]) if t not in st.devices else st.devices[t]
        if d and d.device_type in DC_CATEGORIES:
            return st.control_dc_gauge
    return st.control_ac_gauge


def quote_inputs(st: DrawingState, catalog: Catalog) -> tuple[list[QuoteDevice], list[NodeIn]]:
    devices = []
    for d in st.sorted_devices():
        part = catalog.get(d.part_number)
        cat = part.category if part else (part_category(d) or d.device_type)
        terms = list(d.terminals) if cat == "terminal_block" else []  # module/VFD terminals are not units
        devices.append(QuoteDevice(d.tag, cat, part.part_number if part else None, d.scope, terms))
    nodes = [NodeIn(w.wire_number, wire_gauge(st, w.wire_number, w.tags, w.gauge), list(w.tags))
             for w in st.wires.values()]
    return devices, nodes


def assemble(st: DrawingState, catalog: Catalog) -> Quote:
    devices, nodes = quote_inputs(st, catalog)
    quote, layout, wires = build_quote(st.drawing_id, devices, nodes, catalog, flags=st.flags)
    if not layout.fits:
        quote.notes.append(layout.reason)
    return quote


@dataclass
class RunResult:
    drawing_id: str
    system: str
    reader: str
    quote: Quote | None
    devices: list[WorkingDevice]
    flags: list[Flag]
    usage: dict
    guardrails: dict
    guardrail_events: list[dict]
    steps: int = 0
    tool_calls: int = 0
    seconds: float = 0.0
    error: str | None = None
    trace: list[dict] = field(default_factory=list)
    extraction: list[dict] = field(default_factory=list)

    def to_json(self) -> dict:
        return {
            "drawing_id": self.drawing_id, "system": self.system, "reader": self.reader,
            "quote": self.quote.model_dump() if self.quote else None,
            "devices": [d.model_dump() for d in self.devices],
            "flags": [f.model_dump() for f in self.flags],
            "usage": self.usage, "guardrails": self.guardrails, "guardrail_events": self.guardrail_events,
            "steps": self.steps, "tool_calls": self.tool_calls, "seconds": round(self.seconds, 1),
            "error": self.error,
        }

    def save(self, out_dir: Path) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "result.json").write_text(json.dumps(self.to_json(), indent=1))
        if self.extraction:
            (out_dir / "extraction.json").write_text(json.dumps(self.extraction, indent=1))
        if self.trace:
            with (out_dir / "trace.jsonl").open("w") as f:
                for t in self.trace:
                    f.write(json.dumps(t, default=str) + "\n")
