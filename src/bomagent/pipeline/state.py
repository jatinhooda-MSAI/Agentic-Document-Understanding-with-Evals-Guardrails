"""Merge per-page extractions into one drawing state (devices by tag, wires by number)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from ..catalog.build import MFRS
from ..catalog.catalog import category_from_tag
from ..guardrails.events import GuardrailLog
from ..guardrails.untrusted import scan
from ..rules import tables as T
from ..rules.layout import natural_key
from ..rules.sizing import normalize_gauge
from ..schemas import FIELD_TYPES, PART_CATEGORIES, BomRow, Flag, PageExtraction, WorkingDevice

SCOPE_BY_OTHERS = re.compile(r"BY OTHERS|FURNISHED BY OWNER|OWNER FURNISHED|SUPPLIED BY OWNER|EXISTING|"
                             r"CUSTOMER SUPPLIED|BY CUSTOMER", re.I)
SCOPE_FIELD = re.compile(r"\bFIELD\b", re.I)
SCOPE_DELETED = re.compile(r"\bDELETED\b|\bVOID\b|\bREMOVED\b", re.I)


def norm_tag(tag: str) -> str:
    return re.sub(r"\s+", "", tag.strip().upper())


@dataclass
class MergedWire:
    wire_number: str
    gauge: str | None
    tags: list[str]
    pages: list[int]


@dataclass
class DrawingState:
    drawing_id: str
    devices: dict[str, WorkingDevice]
    wires: dict[str, MergedWire]
    bom_rows: list[BomRow]
    notes: list[str]
    title_block: dict[str, str]
    n_pages: int
    preferred_manufacturer: str | None = None
    control_ac_gauge: str = T.CONTROL_AC_GAUGE
    control_dc_gauge: str = T.CONTROL_DC_GAUGE
    flags: list[Flag] = field(default_factory=list)
    quarantined_text: list[str] = field(default_factory=list)

    def sorted_devices(self) -> list[WorkingDevice]:
        return sorted(self.devices.values(), key=lambda d: natural_key(d.tag))

    def add_flag(self, flag: Flag) -> None:
        key = (flag.kind, tuple(flag.tags), flag.reason)
        if all((f.kind, tuple(f.tags), f.reason) != key for f in self.flags):
            self.flags.append(flag)


def _device_type(types: list[str], tag: str) -> str:
    good = [t for t in types if t and t != "other"]
    if good:
        return Counter(good).most_common(1)[0][0]
    return category_from_tag(tag) or "other"


def merge(pages: list[PageExtraction], drawing_id: str, guard: GuardrailLog | None = None) -> DrawingState:
    guard = guard or GuardrailLog()
    raw: dict[str, dict] = {}
    for p in pages:
        for d in p.devices:
            t = norm_tag(d.tag)
            if not t:
                continue
            r = raw.setdefault(t, {"types": [], "texts": [], "terminals": [], "pages": [], "scope": []})
            r["types"].append(d.device_type)
            for s in d.texts:
                if s and s not in r["texts"]:
                    r["texts"].append(s)
            for term in d.terminals:
                if term not in r["terminals"]:
                    r["terminals"].append(term)
            if p.page not in r["pages"]:
                r["pages"].append(p.page)
            if d.scope_note:
                r["scope"].append(d.scope_note)
    notes: list[str] = []
    for p in pages:
        for n in p.notes:
            if n not in notes:
                notes.append(n)
    title: dict[str, str] = {}
    for p in pages:
        for k, v in p.title_block.items():
            title.setdefault(k, v)
    bom: list[BomRow] = [r for p in pages for r in p.bom_rows]
    # strip-level notes like "TB1: OV-TB-4 FEED-THRU TERMINALS."
    for n in notes:
        m = re.match(r"^\s*(TB\d+)\s*[:=-]\s*(.+)$", n.strip(), re.I)
        if m and norm_tag(m.group(1)) in raw:
            raw[norm_tag(m.group(1))]["texts"].append(m.group(2).strip().rstrip("."))
    devices: dict[str, WorkingDevice] = {}
    for tag, r in raw.items():
        dtype = _device_type(r["types"], tag)
        scope_note = r["scope"][0] if r["scope"] else None
        alltext = " | ".join(r["texts"] + r["scope"])
        if dtype in FIELD_TYPES:
            scope = "field"
        elif SCOPE_DELETED.search(alltext):
            scope = "deleted"
        elif SCOPE_BY_OTHERS.search(alltext):
            scope = "by_others"
        elif SCOPE_FIELD.search(alltext) and dtype not in PART_CATEGORIES:
            scope = "field"
        else:
            scope = "supply"
        terms = sorted(r["terminals"], key=lambda s: (len(s), s))
        devices[tag] = WorkingDevice(tag=tag, device_type=dtype, pages=sorted(r["pages"]), texts=r["texts"],
                                     terminals=terms, scope=scope, scope_note=scope_note)
    for row in bom:
        for t in row.tags:
            t = norm_tag(t)
            if t in devices:
                devices[t].bom_part_number = row.part_number
                devices[t].bom_description = row.description
                devices[t].bom_qty = row.qty
                if SCOPE_BY_OTHERS.search(row.description) and devices[t].scope == "supply":
                    devices[t].scope = "by_others"
    wires: dict[str, MergedWire] = {}
    for p in pages:
        for w in p.wires:
            wn = w.wire_number.strip()
            mw = wires.setdefault(wn, MergedWire(wn, None, [], []))
            g = normalize_gauge(w.gauge)
            if g and mw.gauge is None:
                mw.gauge = g
            for t in w.tags:
                t = norm_tag(t)
                if t not in mw.tags:
                    mw.tags.append(t)
            if p.page not in mw.pages:
                mw.pages.append(p.page)
    # a terminal referenced by a wire (e.g. "TB1-3") exists even if the strip's list missed it
    for w in wires.values():
        for ref in w.tags:
            m = re.match(r"^(TB\d+)-(\w+)$", ref)
            if m and m.group(1) in devices and m.group(2) not in devices[m.group(1)].terminals:
                devices[m.group(1)].terminals.append(m.group(2))
    for d in devices.values():
        if d.terminals:
            d.terminals = sorted(d.terminals, key=lambda s: (len(s), s))
    st = DrawingState(drawing_id, devices, wires, bom, notes, title, len(pages))
    for n in notes:
        m = re.search(r"PREFERRED MANUFACTURER\s*[:\-]?\s*([A-Z ]+?)(?:\s+UNLESS|\.|$)", n.upper())
        if m:
            name = m.group(1).strip()
            for code, full in MFRS.items():
                if full.upper().split()[0] in name:
                    st.preferred_manufacturer = full
        # default gauges from the notes; a misread that isn't a real wire size is ignored, not trusted
        m = re.search(r"CONTROL WIRING\s*#\s*(\d+)", n.upper())
        if m and normalize_gauge(m.group(1)):
            st.control_ac_gauge = normalize_gauge(m.group(1))
        m = re.search(r"24\s*VDC WIRING\s*#\s*(\d+)", n.upper())
        if m and normalize_gauge(m.group(1)):
            st.control_dc_gauge = normalize_gauge(m.group(1))
    # untrusted text guardrail
    texts = [("note", n) for n in notes] + [(f"device {d.tag}", t) for d in devices.values() for t in d.texts]
    texts += [("title block", v) for v in title.values()] + [("bom", r.description) for r in bom]
    for where, t in scan(texts):
        guard.hit("untrusted_text", f"{where}: {t[:160]}")
        st.quarantined_text.append(t)
        st.add_flag(Flag(kind="suspicious_text", reason=f"Instruction-like text in drawing ({where}) was ignored: "
                                                         f"{t[:160]}"))
    return st
