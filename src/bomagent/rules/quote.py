"""Turn resolved devices + a netlist into a priced quote. Pure Python, no model.

The same function prices the ground truth (from the answer key) and the
pipeline's output, so quote error measures reading and resolution mistakes only.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..catalog.catalog import Catalog
from ..schemas import FIELD_TYPES, Flag, Part, Quote, QuoteLine
from . import tables as T
from .layout import Layout, mountable_for, natural_key, plan_layout
from .wiring import NodeIn, WireEstimate, estimate_wiring


@dataclass
class QuoteDevice:
    tag: str
    category: str
    part_number: str | None
    scope: str = "supply"  # supply | by_others | field
    terminals: list[str] = field(default_factory=list)

    @property
    def qty(self) -> int:
        return len(self.terminals) if self.terminals and self.category == "terminal_block" else 1


def typical_part(catalog: Catalog, category: str) -> Part | None:
    parts = sorted(catalog.by_category(category), key=lambda p: (p.unit_price, p.part_number))
    return parts[len(parts) // 2] if parts else None


def _strip_accessories(catalog: Catalog, tb: Part) -> list[tuple[Part, int]]:
    out = []
    for kind, n in (("end barrier", 1), ("end stop", 2)):
        acc = [p for p in catalog.by_category("terminal_accessory")
               if p.manufacturer == tb.manufacturer and p.specs.get("kind") == kind]
        if acc:
            out.append((acc[0], n))
    return out


def build_quote(drawing_id: str, devices: list[QuoteDevice], nodes: list[NodeIn], catalog: Catalog,
                flags: list[Flag] | None = None) -> tuple[Quote, Layout, WireEstimate]:
    in_panel = [d for d in devices if d.scope in ("supply", "by_others") and d.category not in FIELD_TYPES]

    # ---- layout
    mountables = []
    for d in in_panel:
        part = catalog.get(d.part_number)
        cat = part.category if part else d.category
        accs = [catalog.get(a.part_number) for a in part.accessories] if part else []
        m = mountable_for(d.tag, cat, part, [a for a in accs if a], d.terminals, typical_part(catalog, cat))
        if m:
            mountables.append(m)
    layout = plan_layout(mountables)
    wires = estimate_wiring(nodes, layout)

    # ---- lines
    lines: dict[tuple[str, str], QuoteLine] = {}

    def add_line(part: Part, qty: float, tag: str | None, source: str) -> None:
        key = (part.part_number, source)
        if key not in lines:
            lines[key] = QuoteLine(part_number=part.part_number, description=part.description,
                                   category=part.category, qty=0, unit=part.unit, unit_cost=part.unit_price,
                                   extended_sell=0.0, tags=[], source=source)
        ln = lines[key]
        ln.qty += qty
        if tag and tag not in ln.tags:
            ln.tags.append(tag)

    labor_min = 0.0
    for d in sorted(in_panel, key=lambda d: natural_key(d.tag)):
        part = catalog.get(d.part_number)
        if part is None:
            typ = typical_part(catalog, d.category)
            labor_min += (typ.labor_min if typ else 10.0) * d.qty
            continue
        labor_min += part.labor_min * d.qty
        if d.scope != "supply":
            continue
        add_line(part, d.qty, d.tag, "drawing")
        for acc in part.accessories:
            ap = catalog.get(acc.part_number)
            if ap:
                add_line(ap, acc.qty * d.qty, d.tag, "accessory")
                labor_min += ap.labor_min * acc.qty * d.qty
        if part.category == "terminal_block" and d.terminals:
            for ap, n in _strip_accessories(catalog, part):
                add_line(ap, n, d.tag, "accessory")
                labor_min += ap.labor_min * n

    enclosure_pn = None
    if layout.enclosure:
        h, w, dpt = layout.enclosure
        enclosure_pn = f"ENC-{h}{w}{dpt:02d}"
        for pn in (enclosure_pn, f"SUB-{h}{w}"):
            p = catalog.get(pn)
            if p:
                add_line(p, 1, None, "layout")
                labor_min += p.labor_min
        for pn, ft in (("DIN35-STL", layout.din_rail_ft), ("DUCT-2X3", layout.duct_ft)):
            p = catalog.get(pn)
            if p and ft > 0:
                add_line(p, math.ceil(ft), None, "layout")
                labor_min += math.ceil(ft) * T.MIN_PER_FT_DUCT_OR_RAIL
    for g, ft in sorted(wires.ft_by_gauge.items(), key=lambda kv: T.GAUGES.index(kv[0])):
        p = catalog.get(f"MTW-{g}")
        if p and ft > 0:
            add_line(p, math.ceil(ft), None, "wiring")

    labor_min += wires.terminations * T.MIN_PER_TERMINATION
    labor_min += T.MIN_TEST_BASE + T.MIN_TEST_PER_DEVICE * len(in_panel) + T.MIN_DOCUMENTATION

    out_lines = []
    for ln in lines.values():
        ln.extended_sell = round(ln.unit_cost * ln.qty * (1 + T.MATERIAL_MARKUP), 2)
        out_lines.append(ln)
    order = {"drawing": 0, "accessory": 1, "layout": 2, "wiring": 3}
    out_lines.sort(key=lambda ln: (order[ln.source], ln.category, ln.part_number))
    material = round(sum(ln.extended_sell for ln in out_lines), 2)
    hours = round(labor_min / 60.0, 2)
    labor_cost = round(hours * T.LABOR_RATE_PER_HR, 2)
    quote = Quote(
        drawing_id=drawing_id, lines=out_lines, wire_ft_by_gauge=wires.ft_by_gauge,
        terminations=wires.terminations, enclosure=enclosure_pn, enclosure_fits=layout.fits,
        labor_hours=hours, labor_cost=labor_cost, material_sell=material,
        total=round(material + labor_cost, 2), flags=list(flags or []),
        status="needs_review" if flags else "draft",
    )
    return quote, layout, wires
