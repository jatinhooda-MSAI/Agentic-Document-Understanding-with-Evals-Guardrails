"""How parts are written on drawings: descriptions, abbreviations, ambiguous variants."""

from __future__ import annotations

import random

from ..schemas import Part


def _coil(c: str, rng: random.Random) -> str:
    v, kind = c[:-3], c[-2:]  # "24VDC" -> ("24", "DC")
    return rng.choice([f"{v}V{kind}", f"{v} V{kind}", f"{v}V{kind}"])


def _contact(c: str, rng: random.Random) -> str:
    if c in ("1NO", "1NC"):
        return rng.choice([c, "N.O." if c == "1NO" else "N.C."])
    return c


def describe(part: Part, rng: random.Random) -> str:
    """A realistic, fully specified description (every key spec is present)."""
    s = part.specs
    c = part.category
    if c == "circuit_breaker":
        p, a, cv = s["poles"], s["amps"], s["curve"]
        return rng.choice([f"CB {p}P {a}A {cv}-CURVE", f"MCB {p}P {cv}{a}", f"BREAKER, {p}-POLE, {a}A, CURVE {cv}",
                           f"{p}P {cv}{a} CB"])
    if c == "contactor":
        a, coil = s["amps"], _coil(str(s["coil"]), rng)
        return rng.choice([f"CONTACTOR {a}A {coil} COIL", f"CONT 3P {a}A {coil}", f"MAG CONTACTOR {a}A, {coil} COIL",
                           f"{a}A CONTACTOR {coil}"])
    if c == "overload_relay":
        r = s["range"]
        return rng.choice([f"OL RELAY {r}A", f"OVERLOAD {r}A", f"THERMAL OL {r}A"])
    if c == "disconnect":
        return rng.choice([f"DISCONNECT {s['amps']}A 3P", f"{s['amps']}A NON-FUSED DISC SW"])
    if c == "power_distribution_block":
        return rng.choice([f"PDB 3P {s['amps']}A", f"POWER DIST BLOCK {s['amps']}A"])
    if c == "fuse":
        return rng.choice([f"FUSE CC {s['amps']}A", f"{s['amps']}A CLASS CC FUSE"])
    if c == "vfd":
        return rng.choice([f"VFD {s['hp']:g}HP {s['voltage']}V", f"AC DRIVE {s['hp']:g} HP {s['voltage']}VAC"])
    if c == "control_transformer":
        va, pri = s["va"], s["primary"]
        return rng.choice([f"XFMR {va}VA {pri}-120V", f"CONTROL TRANSFORMER {va}VA {pri}V/120V", f"CPT {va}VA {pri}:120V"])
    if c == "power_supply":
        return rng.choice([f"24VDC PS {s['amps']:g}A", f"POWER SUPPLY 24VDC {s['amps']:g}A"])
    if c == "plc_cpu":
        name = {1: "BASIC", 2: "STANDARD", 3: "ADVANCED"}[int(s["tier"])]
        return rng.choice([f"PLC CPU {name}", f"CPU TIER {s['tier']}"])
    if c == "plc_io_module":
        return {"DI16": rng.choice(["DI16 MODULE", "16 PT DIGITAL INPUT"]),
                "DO16R": rng.choice(["DO16R RELAY OUTPUT", "16 PT RELAY OUTPUT"]),
                "DO16T": rng.choice(["DO16T MODULE", "16 PT TRANSISTOR OUTPUT"]),
                "AI4": rng.choice(["AI4 MODULE", "4 CH ANALOG INPUT"]),
                "AO4": rng.choice(["AO4 MODULE", "4 CH ANALOG OUTPUT"])}[str(s["io_type"])]
    if c == "relay":
        ct = "DPDT" if s["contacts"] == 2 else "4PDT"
        coil = _coil(str(s["coil"]), rng)
        return rng.choice([f"RELAY {ct} {coil}", f"ICE CUBE RELAY {ct} {coil} COIL", f"CR {ct} {coil}"])
    if c == "pushbutton":
        col, ct = str(s["color"]).upper(), _contact(str(s["contact"]), rng)
        return rng.choice([f"PB {col} {ct}", f"PUSHBUTTON {col} {ct}", f"22MM PB {col} {ct}"])
    if c == "estop":
        return rng.choice([f"E-STOP 40MM {s['contact']}", f"EMERGENCY STOP MUSHROOM {s['contact']}"])
    if c == "selector_switch":
        op = "MAINT" if s["operation"] == "maintained" else "SPR RET"
        return rng.choice([f"SEL SW {s['positions']}-POS {op} {s['contact']}",
                           f"SELECTOR {s['positions']}POS {op} {s['contact']}"])
    if c == "pilot_light":
        col = str(s["color"]).upper()
        return rng.choice([f"PILOT LT {col} {s['voltage']}", f"LED INDICATOR {col} {s['voltage']}",
                           f"PL {col} {s['voltage']}"])
    if c == "terminal_block":
        if s.get("kind") == "ground":
            return "GND TB 4MM2"
        return rng.choice([f"TB {s['size']}MM2", f"TERMINAL {s['size']}MM2 FEED-THRU"])
    if c == "ethernet_switch":
        return rng.choice([f"ENET SW {s['ports']}-PORT", f"ETHERNET SWITCH {s['ports']} PORT"])
    return part.description


def describe_ambiguous(part: Part, rng: random.Random) -> str | None:
    """A description that leaves out the size; the size must come from drawing context."""
    s = part.specs
    c = part.category
    if c == "contactor":
        coil = _coil(str(s["coil"]), rng)
        return rng.choice([f"CONTACTOR 3P {coil} COIL", f"MAG CONTACTOR, {coil} COIL - SIZE PER MOTOR"])
    if c == "overload_relay":
        return rng.choice(["OVERLOAD RELAY - SET TO MOTOR FLA", "THERMAL OL, RANGE PER MOTOR"])
    if c == "vfd":
        return rng.choice([f"VFD {s['voltage']}V - SIZE PER MOTOR", f"AC DRIVE {s['voltage']}VAC, MATCH MOTOR HP"])
    if c == "terminal_block" and s.get("kind") != "ground":
        return rng.choice(["TERMINAL BLOCK, FEED-THRU", "TB FEED-THRU, SIZE FOR CONDUCTOR"])
    return None


AMBIGUOUS_CATEGORIES = {"contactor", "overload_relay", "vfd", "terminal_block"}

FIELD_TEXT = {
    "LS": "LEVEL SWITCH", "FS": "FLOW SWITCH", "PSW": "PRESSURE SWITCH", "PT": "PRESSURE XMTR 4-20MA",
    "SOL": "SOLENOID VALVE 120VAC",
}
