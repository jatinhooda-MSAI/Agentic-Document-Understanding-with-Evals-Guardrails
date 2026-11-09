"""Build the synthetic parts catalog.

All manufacturers and part numbers are fictional. Prices are plausible but invented.
Three manufacturers (Orvane, Telwick, Quillon) make overlapping product lines with
different part-number schemes, so cross-manufacturer substitution is a real task.
A fourth (Zentrix) is NOT in the catalog: the generator uses it to plant
"part missing from the catalog" cases.

Run: python -m bomagent.catalog.build  ->  data/catalog/catalog.json
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..rules import tables as T
from ..schemas import Accessory, Part

MFRS = {
    "OV": "Orvane Controls",
    "TW": "Telwick Electric",
    "QA": "Quillon Automation",
}
MFR_FACTOR = {"OV": 1.00, "TW": 1.08, "QA": 0.93}
SHOP = "Shop Stock"
FOREIGN_MFR = "Zentrix"

COLORS = {"green": ("GRN", "G"), "red": ("RED", "R"), "black": ("BLK", "K"), "blue": ("BLU", "B"),
          "yellow": ("YEL", "Y"), "white": ("WHT", "W"), "amber": ("AMB", "A")}
PB_COLORS = ["green", "red", "black", "blue", "yellow"]
PL_COLORS = ["green", "red", "white", "amber", "blue"]
COILS = ["120VAC", "24VDC", "24VAC"]
TB_SIZES = {"2.5": ("18", "14", 1.10, 5.2), "4": ("18", "12", 1.40, 6.2), "6": ("16", "10", 2.10, 8.2),
            "10": ("14", "8", 3.20, 10.2), "16": ("12", "6", 4.80, 12.2), "35": ("8", "2", 9.50, 16.2)}
CPU_TIERS = {1: 250.0, 2: 520.0, 3: 1100.0}
IO_TYPES = {"DI16": 180.0, "DO16R": 230.0, "DO16T": 190.0, "AI4": 320.0, "AO4": 360.0}

# Specs that make two parts interchangeable (used for substitutes and scoring).
KEY_SPECS: dict[str, list[str]] = {
    "disconnect": ["amps"],
    "power_distribution_block": ["amps"],
    "circuit_breaker": ["poles", "amps", "curve"],
    "fuse": ["amps"],
    "fuse_holder": ["poles"],
    "contactor": ["amps", "coil"],
    "overload_relay": ["range"],
    "vfd": ["hp", "voltage"],
    "control_transformer": ["va", "primary"],
    "power_supply": ["amps"],
    "plc_cpu": ["tier"],
    "plc_io_module": ["io_type"],
    "relay": ["contacts", "coil"],
    "relay_socket": ["contacts"],
    "pushbutton": ["color", "contact"],
    "estop": ["contact"],
    "selector_switch": ["positions", "operation", "contact"],
    "pilot_light": ["color", "voltage"],
    "terminal_block": ["size", "kind"],
    "terminal_accessory": ["kind"],
    "ethernet_switch": ["ports"],
}


def _noise(pn: str, spread: float = 0.05) -> float:
    h = int(hashlib.sha256(pn.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return 1.0 + (h * 2 - 1) * spread


def _price(pn: str, base: float, mfr: str) -> float:
    return round(base * MFR_FACTOR.get(mfr, 1.0) * _noise(pn), 2)


def _hp_code(hp: float) -> str:
    return f"{hp:.1f}".replace(".", "P")


def _coil_code(mfr: str, coil: str) -> str:
    return {
        "OV": {"120VAC": "A120", "24VDC": "D24", "24VAC": "A24"},
        "TW": {"120VAC": "120A", "24VDC": "24D", "24VAC": "24A"},
        "QA": {"120VAC": "Q1", "24VDC": "D2", "24VAC": "Q2"},
    }[mfr][coil]


def _contactor_frame(amps: float) -> tuple[float, float]:
    if amps <= 12:
        return 45, 80
    if amps <= 32:
        return 54, 90
    if amps <= 65:
        return 70, 120
    return 90, 140


def _vfd_frame(hp: float) -> tuple[float, float]:
    if hp <= 2:
        return 90, 200
    if hp <= 5:
        return 120, 250
    if hp <= 10:
        return 150, 300
    if hp <= 20:
        return 200, 380
    return 230, 420


def build_parts() -> list[Part]:
    parts: list[Part] = []

    def add(m: str, pn: str, cat: str, desc: str, specs: dict, base: float, labor: float,
            w: float = 0, h: float = 0, mount: str = "din", acc: list[tuple[str, int]] | None = None,
            unit: str = "ea") -> None:
        mfr_name = MFRS.get(m, SHOP)
        parts.append(Part(
            part_number=pn, manufacturer=mfr_name, category=cat, description=desc, specs=specs,
            unit=unit, unit_price=_price(pn, base, m), labor_min=labor, width_mm=w, height_mm=h,
            mount=mount, accessories=[Accessory(part_number=a, qty=q) for a, q in (acc or [])],
        ))

    for m in MFRS:
        # --- disconnects
        for a in T.DISCONNECT_AMPS:
            pn = {"OV": f"OV-DS3-{a}", "TW": f"TW{a:03d}DS3", "QA": f"QDS{a}"}[m]
            base = {30: 120, 60: 180, 100: 320, 200: 650}[a]
            w, h = {30: (90, 120), 60: (90, 120), 100: (120, 160), 200: (160, 220)}[a]
            add(m, pn, "disconnect", f"DISCONNECT SWITCH, 3P, {a}A, NON-FUSED, W/ HANDLE",
                {"amps": a, "poles": 3}, base, 45, w, h, "panel")
        # --- power distribution blocks
        for a in T.PDB_AMPS:
            pn = {"OV": f"OV-PDB3-{a}", "TW": f"TWPD{a}", "QA": f"QPB{a}"}[m]
            w, h = {115: (60, 100), 175: (80, 120), 310: (110, 160)}[a]
            add(m, pn, "power_distribution_block", f"POWER DISTRIBUTION BLOCK, 3P, {a}A",
                {"amps": a, "poles": 3}, {115: 90, 175: 140, 310: 260}[a], 20, w, h, "panel")
        # --- breakers
        for p in (1, 2, 3):
            for a in T.STANDARD_BREAKER_AMPS:
                for curve in ("C", "D"):
                    if curve == "D" and p != 3:
                        continue
                    pn = {"OV": f"OV-MCB-{p}P-{curve}{a}", "TW": f"TWB{p}{a:03d}{curve}",
                          "QA": f"QA{p}{curve}{a:03d}"}[m]
                    base = (18 + 0.6 * a) * (1 if p == 1 else 2.1 if p == 2 else 3.0)
                    base *= 1.15 if curve == "D" else 1.0
                    add(m, pn, "circuit_breaker",
                        f"CIRCUIT BREAKER, {p}P, {a}A, CURVE {curve}, 480Y/277VAC",
                        {"poles": p, "amps": a, "curve": curve}, base, 6 + 2 * p, 18 * p, 90)
        # --- fuses and holders (class CC)
        for a in T.FUSE_AMPS:
            pn = {"OV": f"OV-FCC-{a}", "TW": f"TWF-CC{a}", "QA": f"QFCC{a:02d}"}[m]
            holder = {"OV": "OV-FH-CC-1P", "TW": "TWFH1CC", "QA": "QFH1"}[m]
            add(m, pn, "fuse", f"FUSE, CLASS CC, {a}A, 600V, TIME DELAY", {"amps": a, "class": "CC"},
                9.0, 1, 0, 0, "none", acc=[(holder, 1)])
        for p in (1, 2, 3):
            pn = {"OV": f"OV-FH-CC-{p}P", "TW": f"TWFH{p}CC", "QA": f"QFH{p}"}[m]
            add(m, pn, "fuse_holder", f"FUSE HOLDER, CLASS CC, {p}P, DIN RAIL", {"poles": p, "class": "CC"},
                14.0 * p, 6 * p, 18 * p, 80)
        # --- contactors
        for a in T.CONTACTOR_AMPS:
            for coil in COILS:
                cc = _coil_code(m, coil)
                pn = {"OV": f"OV-C{a:02d}-{cc}", "TW": f"TWK{a}-{cc}", "QA": f"QC{a:03d}{cc}"}[m]
                w, h = _contactor_frame(a)
                base = (45 + 4.2 * a) * (1.15 if coil == "24VDC" else 1.0)
                add(m, pn, "contactor", f"CONTACTOR, 3P, {a}A AC-3, {coil} COIL, 2NO AUX",
                    {"amps": a, "coil": coil, "poles": 3}, base, 15, w, h)
        # --- overload relays
        for i, (lo, hi) in enumerate(T.OVERLOAD_RANGES):
            code = "ABCDEFGHJKLMNPRS"[i]
            pn = {"OV": f"OV-OL-{code}", "TW": f"TWOL-{int(lo * 100):04d}{int(hi * 10):03d}",
                  "QA": f"QOL{i + 1:02d}"}[m]
            w, _ = _contactor_frame(hi)
            add(m, pn, "overload_relay", f"OVERLOAD RELAY, THERMAL, {lo:g}-{hi:g}A, 1NO1NC",
                {"range": f"{lo:g}-{hi:g}", "lo": lo, "hi": hi}, 60 + 1.5 * hi, 10, w, 70)
        # --- VFDs
        for v in (480, 240):
            for hp in T.VFD_HP[v]:
                vc = 4 if v == 480 else 2
                pn = {"OV": f"OV-VF{vc}-{_hp_code(hp)}", "TW": f"TWD{_hp_code(hp)}-{vc}",
                      "QA": f"QVD{vc}-{hp:g}"}[m]
                w, h = _vfd_frame(hp)
                base = (400 + 120 * hp) if v == 480 else (350 + 110 * hp)
                add(m, pn, "vfd", f"VARIABLE FREQUENCY DRIVE, {hp:g}HP, {v}VAC 3PH IN",
                    {"hp": hp, "voltage": v}, base, 60, w, h, "panel")
        # --- control transformers
        for pri in (480, 240):
            for va in T.TRANSFORMER_VA:
                pn = {"OV": f"OV-CT{va}-{pri}", "TW": f"TWX{va}{'H' if pri == 480 else 'L'}",
                      "QA": f"QXF{va:04d}{pri}"}[m]
                w, h = (90, 80) if va <= 150 else (110, 100) if va <= 350 else (130, 120) if va <= 750 else (150, 140)
                add(m, pn, "control_transformer", f"CONTROL TRANSFORMER, {va}VA, {pri}V PRI, 120V SEC",
                    {"va": va, "primary": pri, "secondary": 120}, 60 + 0.45 * va, 30, w, h, "panel")
        # --- 24VDC power supplies
        for a in T.PS_AMPS:
            pn = {"OV": f"OV-PS24-{int(a * 10):03d}", "TW": f"TWP24-{a:g}A", "QA": f"QPS24{int(a * 10):03d}"}[m]
            w, h = {2.5: (40, 90), 5.0: (50, 100), 10.0: (65, 110), 20.0: (85, 125)}[a]
            add(m, pn, "power_supply", f"POWER SUPPLY, 24VDC, {a:g}A, 120VAC IN",
                {"amps": a, "voltage": 24}, {2.5: 70, 5.0: 110, 10.0: 190, 20.0: 340}[a], 15, w, h)
        # --- PLC
        for tier, base in CPU_TIERS.items():
            pn = {"OV": f"OV-PLC-C{tier}", "TW": f"TW-CPU{tier}00", "QA": f"QPLC-{tier}"}[m]
            tier_name = {1: "BASIC", 2: "STANDARD", 3: "ADVANCED"}[tier]
            add(m, pn, "plc_cpu", f"PLC CPU, TIER {tier} ({tier_name}), ETHERNET, 24VDC", {"tier": tier},
                base, 30, 100, 100)
        for io, base in IO_TYPES.items():
            tw = {"DI16": "16DI", "DO16R": "16DOR", "DO16T": "16DOT", "AI4": "4AI", "AO4": "4AO"}[io]
            pn = {"OV": f"OV-IO-{io}", "TW": f"TW-{tw}", "QA": f"QIO-{io}"}[m]
            io_desc = {"DI16": "16 PT DIGITAL INPUT 24VDC", "DO16R": "16 PT RELAY OUTPUT",
                       "DO16T": "16 PT TRANSISTOR OUTPUT 24VDC", "AI4": "4 CH ANALOG INPUT",
                       "AO4": "4 CH ANALOG OUTPUT"}[io]
            add(m, pn, "plc_io_module", f"PLC I/O MODULE, {io}, {io_desc}", {"io_type": io}, base, 15, 36, 100)
        # --- relays and sockets
        for c in (2, 4):
            spn = {"OV": f"OV-SKT-{c}C", "TW": f"TWS{c}", "QA": f"QRS{c}"}[m]
            add(m, spn, "relay_socket", f"RELAY SOCKET, {c}PDT, DIN RAIL", {"contacts": c},
                8.0 if c == 2 else 10.0, 4, 28 if c == 2 else 31, 80)
            for coil in ("24VDC", "120VAC"):
                cc = _coil_code(m, coil)
                pn = {"OV": f"OV-RLY-{c}C-{cc}", "TW": f"TWR{c}-{cc}", "QA": f"QR{c}{cc}"}[m]
                add(m, pn, "relay", f"CONTROL RELAY, {c}PDT, {coil} COIL, PLUG-IN",
                    {"contacts": c, "coil": coil}, 12.0 if c == 2 else 16.0, 2, 0, 0, "none", acc=[(spn, 1)])
        # --- operators (door mounted)
        for color in PB_COLORS:
            c3, c1 = COLORS[color]
            for contact in ("1NO", "1NC"):
                code = "10" if contact == "1NO" else "01"
                pn = {"OV": f"OV-PB-{c3}-{contact}", "TW": f"TW22PB{c1}{code}", "QA": f"QPB{c1}{code}"}[m]
                add(m, pn, "pushbutton", f"PUSHBUTTON, 22MM, FLUSH, {color.upper()}, {contact}",
                    {"color": color, "contact": contact}, 28.0, 15, 0, 0, "door")
        for contact in ("1NC", "2NC"):
            code = "01" if contact == "1NC" else "02"
            pn = {"OV": f"OV-ES40-{contact}", "TW": f"TW40ES{code}", "QA": f"QES{code}"}[m]
            add(m, pn, "estop", f"E-STOP, 40MM MUSHROOM, TWIST RELEASE, {contact}",
                {"contact": contact}, 65.0, 20, 0, 0, "door")
        for pos in (2, 3):
            for op in ("M", "S"):
                for contact in ("1NO", "2NO"):
                    code = "10" if contact == "1NO" else "20"
                    pn = {"OV": f"OV-SS{pos}{op}-{contact}", "TW": f"TW22SS{pos}{op}{code}",
                          "QA": f"QSS{pos}{op}{code}"}[m]
                    opname = "MAINTAINED" if op == "M" else "SPRING RETURN"
                    add(m, pn, "selector_switch", f"SELECTOR SWITCH, 22MM, {pos}-POS, {opname}, {contact}",
                        {"positions": pos, "operation": opname.lower(), "contact": contact},
                        38.0 if pos == 2 else 45.0, 15, 0, 0, "door")
        for color in PL_COLORS:
            c3, c1 = COLORS[color]
            for volt in ("120VAC", "24VDC"):
                vc = {"OV": "A120" if volt == "120VAC" else "D24", "TW": "120" if volt == "120VAC" else "24",
                      "QA": "Q1" if volt == "120VAC" else "D2"}[m]
                pn = {"OV": f"OV-PL-{c3}-{vc}", "TW": f"TW22PL{c1}{vc}", "QA": f"QPL{c1}{vc}"}[m]
                add(m, pn, "pilot_light", f"PILOT LIGHT, 22MM, LED, {color.upper()}, {volt}",
                    {"color": color, "voltage": volt}, 32.0, 15, 0, 0, "door")
        # --- terminal blocks and accessories
        for size, (min_g, max_g, base, width) in TB_SIZES.items():
            pn = {"OV": f"OV-TB-{size}", "TW": f"TWT{size}", "QA": f"QTB{size}"}[m]
            add(m, pn, "terminal_block", f"TERMINAL BLOCK, FEED-THRU, {size}MM2, {min_g}-{max_g} AWG",
                {"size": size, "kind": "feed-through", "min_awg": min_g, "max_awg": max_g}, base, 2, width, 50)
        gpn = {"OV": "OV-TBG-4", "TW": "TWTG4", "QA": "QTBG4"}[m]
        add(m, gpn, "terminal_block", "TERMINAL BLOCK, GROUND, 4MM2, 18-12 AWG",
            {"size": "4", "kind": "ground", "min_awg": "18", "max_awg": "12"}, 4.50, 2, 6.2, 50)
        for kind, base, width in (("end barrier", 0.60, 1.0), ("end stop", 1.20, 9.0)):
            suffix = "EB" if kind == "end barrier" else "ES"
            pn = {"OV": f"OV-TB-{suffix}", "TW": f"TWT-{suffix}", "QA": f"QTB-{suffix}"}[m]
            add(m, pn, "terminal_accessory", f"TERMINAL {kind.upper()}", {"kind": kind}, base, 1, width, 50)
        # --- ethernet switches
        for ports in (5, 8):
            pn = {"OV": f"OV-ENET-{ports}", "TW": f"TWE{ports}", "QA": f"QSW{ports}"}[m]
            add(m, pn, "ethernet_switch", f"UNMANAGED ETHERNET SWITCH, {ports}-PORT, 24VDC",
                {"ports": ports}, 160.0 if ports == 5 else 240.0, 15, 30 if ports == 5 else 45, 100)

    # --- shop stock: enclosures, subpanels, rail, duct, wire
    for h, w, d in T.ENCLOSURE_SIZES:
        area = h * w
        base = 120 + 0.9 * area + 8 * d
        add("SHOP", f"ENC-{h}{w}{d:02d}", "enclosure", f"ENCLOSURE, NEMA 12, {h}X{w}X{d} IN, STEEL",
            {"height_in": h, "width_in": w, "depth_in": d}, base, 90 + 0.05 * area, 0, 0, "none")
        add("SHOP", f"SUB-{h}{w}", "subpanel", f"SUBPANEL, {h}X{w} IN ENCLOSURE",
            {"height_in": h, "width_in": w}, 25 + 0.08 * area, 20, 0, 0, "none")
    add("SHOP", "DIN35-STL", "din_rail", "DIN RAIL, 35MM, STEEL, PER FT", {}, 2.50, 0, unit="ft", mount="none")
    add("SHOP", "DUCT-2X3", "wire_duct", "WIRE DUCT, 2X3 IN, SLOTTED, W/ COVER, PER FT", {}, 4.00, 0,
        unit="ft", mount="none")
    wire_price = {"18": 0.10, "16": 0.13, "14": 0.18, "12": 0.26, "10": 0.40, "8": 0.70, "6": 1.10,
                  "4": 1.70, "3": 2.10, "2": 2.60, "1": 3.30, "1/0": 4.10, "2/0": 5.00, "3/0": 6.20}
    for g, p in wire_price.items():
        add("SHOP", f"MTW-{g}", "wire", f"WIRE, MTW, #{g} AWG, STRANDED CU, PER FT", {"gauge": g}, p, 0,
            unit="ft", mount="none")
    return parts


def build_catalog(path: Path) -> list[Part]:
    parts = build_parts()
    pns = [p.part_number for p in parts]
    assert len(pns) == len(set(pns)), "duplicate part numbers in catalog"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([p.model_dump() for p in parts], indent=1))
    return parts


def foreign_part_number(category: str, specs: dict) -> str:
    """A plausible-looking Zentrix part number (never in the catalog)."""
    h = hashlib.sha256(json.dumps(specs, sort_keys=True).encode()).hexdigest()[:3].upper()
    code = {
        "contactor": lambda s: f"ZX-MC{s.get('amps', 0)}-{h}",
        "circuit_breaker": lambda s: f"ZX-B{s.get('poles', 3)}{s.get('amps', 0)}-{h}",
        "overload_relay": lambda s: f"ZX-TOL-{h}",
        "vfd": lambda s: f"ZX-DRV{str(s.get('hp', 0)).replace('.', '')}-{h}",
        "power_supply": lambda s: f"ZX-PSU24-{h}",
        "relay": lambda s: f"ZX-R{s.get('contacts', 2)}-{h}",
        "pilot_light": lambda s: f"ZX-IND-{h}",
        "pushbutton": lambda s: f"ZX-OP-{h}",
        "control_transformer": lambda s: f"ZX-T{s.get('va', 0)}-{h}",
    }.get(category, lambda s: f"ZX-{category[:3].upper()}-{h}")
    return code(specs)


if __name__ == "__main__":
    from ..config import CATALOG_PATH

    ps = build_catalog(CATALOG_PATH)
    by_cat: dict[str, int] = {}
    for p in ps:
        by_cat[p.category] = by_cat.get(p.category, 0) + 1
    print(f"wrote {len(ps)} parts to {CATALOG_PATH}")
    for c, n in sorted(by_cat.items()):
        print(f"  {c:28s} {n}")
