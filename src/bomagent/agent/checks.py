"""Deterministic verification checks the agent can run (and the report can show)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from ..catalog.catalog import Catalog, parse_specs
from ..rules import sizing
from ..rules.quote import build_quote
from ..schemas import FIELD_TYPES
from ..pipeline.assemble import quote_inputs
from ..pipeline.state import DrawingState


def _hp_voltage(texts: list[str]) -> tuple[float | None, int | None]:
    s = parse_specs(" ".join(texts))
    v = s.get("voltage")
    if v is None:
        m = re.search(r"\b(480|240)\s*V", " ".join(texts).upper())
        v = int(m.group(1)) if m else None
    return s.get("hp"), v


def run_checks(st: DrawingState, catalog: Catalog, symbol_counts: dict[int, dict[str, int]] | None = None,
               confirmed: set[str] | None = None) -> dict:
    confirmed = confirmed or set()
    out: dict = {}
    supply = [d for d in st.sorted_devices() if d.scope == "supply"]
    flagged = {t for f in st.flags for t in f.tags}

    out["unresolved"] = [d.tag for d in supply if not d.part_number and d.tag not in flagged]
    out["low_confidence"] = [
        {"tag": d.tag, "part_number": d.part_number, "method": d.method, "confidence": d.confidence}
        for d in supply if d.part_number and d.confidence < 0.9 and d.tag not in confirmed]

    # gauge vs breaker on wires that land on each breaker
    gauge_issues = []
    for d in st.sorted_devices():
        part = catalog.get(d.part_number)
        amps = part.specs.get("amps") if part and part.category == "circuit_breaker" else None
        if amps is None:
            continue
        for w in st.wires.values():
            if d.tag in w.tags and w.gauge:
                r = sizing.check_gauge_vs_breaker(w.gauge, float(amps))
                if r["ok"] is False:
                    gauge_issues.append({"breaker": d.tag, "wire": w.wire_number, **r})
    out["gauge_vs_breaker"] = gauge_issues

    # motor branches: house-rule sizing next to what was resolved for same-numbered devices
    motors = []
    for m in st.sorted_devices():
        if m.device_type != "motor":
            continue
        hp, v = _hp_voltage(m.texts)
        if not hp or not v:
            motors.append({"motor": m.tag, "note": "HP or voltage not read"})
            continue
        n = re.sub(r"^\D+", "", m.tag)
        rec = {"motor": m.tag, "hp": hp, "voltage": v}
        try:
            rec["house_rule"] = sizing.size_motor_circuit(hp, v, "vfd" if f"VFD{n}" in st.devices else "dol")
        except sizing.SizingError as e:
            rec["house_rule"] = str(e)
        rec["resolved"] = {t: st.devices[t].part_number for t in (f"CB{n}", f"K{n}", f"OL{n}", f"VFD{n}")
                           if t in st.devices}
        motors.append(rec)
    out["motor_branches"] = motors

    # BOM vs drawing
    if st.bom_rows:
        issues = []
        bom_tags = set()
        for r in st.bom_rows:
            tags = [t.upper() for t in r.tags]
            bom_tags.update(tags)
            n_draw = sum(st.devices[t].qty for t in tags if t in st.devices)
            if n_draw != r.qty:
                issues.append({"bom_item": r.item, "bom_qty": r.qty, "drawing_qty": n_draw, "tags": tags})
            for t in tags:
                if t not in st.devices:
                    issues.append({"bom_item": r.item, "tag_not_on_drawing": t})
        for d in supply:
            if d.tag not in bom_tags:
                issues.append({"tag_missing_from_bom": d.tag, "device_type": d.device_type})
        out["bom_vs_drawing"] = issues

    # symbol counts (from count_symbols) vs devices read on each page
    if symbol_counts:
        cat_map = {"pushbutton": ["pushbutton"], "emergency_stop": ["estop"], "selector_switch": ["selector_switch"],
                   "pilot_light": ["pilot_light"], "circuit_breaker": ["circuit_breaker"], "fuse": ["fuse"],
                   "motor": ["motor"], "vfd": ["vfd"], "transformer": ["control_transformer"]}
        diffs = []
        for page, counts in sorted(symbol_counts.items()):
            on_page = Counter(d.device_type for d in st.devices.values() if page in d.pages)
            terms = sum(len(d.terminals) for d in st.devices.values() if page in d.pages
                        and d.device_type == "terminal_block")
            for sym_name, n in counts.items():
                if sym_name == "terminal":
                    have = terms
                elif sym_name in cat_map:
                    have = sum(on_page[c] for c in cat_map[sym_name])
                else:
                    continue
                if have != n:
                    diffs.append({"page": page, "symbol": sym_name, "symbols_counted": n, "devices_read": have})
        out["symbol_counts_vs_devices"] = diffs

    # coil / lamp voltage vs the control circuit it sits in
    dc_names = {"+24", "0V", "24V", "+24V", "0VDC"}
    dc_cats = {"plc_io_module", "plc_cpu", "ethernet_switch"}
    coil_issues = []
    for d in supply:
        p = catalog.get(d.part_number)
        if not p or p.category not in ("contactor", "relay", "pilot_light"):
            continue
        rated = str(p.specs.get("voltage" if p.category == "pilot_light" else "coil", ""))
        control = [w for w in st.wires.values() if d.tag in w.tags and not (w.gauge and w.gauge not in (
            st.control_ac_gauge, st.control_dc_gauge))]
        if not control:
            continue
        is_dc = any(w.wire_number.upper() in dc_names or any(
            (st.devices.get(t.split("-")[0]) and st.devices[t.split("-")[0]].device_type in dc_cats)
            for t in w.tags) for w in control)
        circuit = "24VDC" if is_dc else "120VAC"
        if rated and rated != circuit:
            coil_issues.append({"tag": d.tag, "part_number": p.part_number, "rated": rated,
                                "circuit_appears_to_be": circuit,
                                "evidence_wires": [w.wire_number for w in control][:6]})
    out["coil_voltage_vs_circuit"] = coil_issues

    # terminal size vs the conductors landed on it
    term_issues = []
    for d in supply:
        p = catalog.get(d.part_number)
        if not p or p.category != "terminal_block":
            continue
        lo_g, hi_g = str(p.specs.get("min_awg", "18")), str(p.specs.get("max_awg", "12"))
        for w in st.wires.values():
            if not w.gauge or not any(t == d.tag or t.startswith(d.tag + "-") for t in w.tags):
                continue
            gi = sizing.gauge_index(w.gauge)
            if not (sizing.gauge_index(lo_g) <= gi <= sizing.gauge_index(hi_g)):
                term_issues.append({"strip": d.tag, "part_number": p.part_number, "accepts": f"{lo_g}-{hi_g} AWG",
                                    "wire": w.wire_number, "gauge": w.gauge})
    out["terminal_range_vs_wire"] = term_issues[:20]

    # notes that change scope or quantity (spares, revisions, deletions)
    out["notes_affecting_scope_or_qty"] = [n for n in st.notes if re.search(
        r"SPARE|DELETED|REVISION|\bREV\b|DO NOT SUPPLY|IN ADDITION|PROVIDE \d", n.upper())]
    out["devices_marked_deleted"] = [d.tag for d in st.sorted_devices() if d.scope == "deleted"]

    # line items by category (what will be quoted)
    by_cat: dict[str, int] = defaultdict(int)
    for d in supply:
        p = catalog.get(d.part_number)
        if p:
            by_cat[p.category] += d.qty
    out["quoted_qty_by_category"] = dict(sorted(by_cat.items()))

    # enclosure fit
    devices, nodes = quote_inputs(st, catalog)
    q, layout, _ = build_quote(st.drawing_id, devices, nodes, catalog)
    out["enclosure"] = {"selected": q.enclosure, "fits": layout.fits, "rows": layout.rows,
                        "door_devices": len(layout.door_tags)}

    # preferred manufacturer: parts chosen from another brand without a printed part number
    if st.preferred_manufacturer:
        off = []
        for d in supply:
            p = catalog.get(d.part_number)
            if p and p.manufacturer != st.preferred_manufacturer and d.method not in ("exact_pn", "bom_pn"):
                off.append({"tag": d.tag, "part_number": p.part_number, "manufacturer": p.manufacturer})
        out["non_preferred_manufacturer"] = off
    if st.quarantined_text:
        out["quarantined_drawing_text"] = st.quarantined_text
    out["field_or_by_others"] = [{"tag": d.tag, "scope": d.scope} for d in st.sorted_devices()
                                 if d.scope != "supply" and d.device_type not in FIELD_TYPES]
    return out
