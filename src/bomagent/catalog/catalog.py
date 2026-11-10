"""Catalog lookup and search: the deterministic part of part resolution.

Both the baseline pipeline and the agent's tools call into this module. The agent
gets the same search the baseline uses; what it adds is judgment about which
query to run, when to trust a result, and when to escalate.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from rapidfuzz import fuzz, process

from ..config import CATALOG_PATH
from ..schemas import Part
from .build import KEY_SPECS

MANUFACTURER_WORDS = {"ORVANE": "Orvane Controls", "TELWICK": "Telwick Electric", "QUILLON": "Quillon Automation"}

CATEGORY_KEYWORDS: list[tuple[str, str]] = [
    # (regex, category) checked in order; first hit wins
    (r"\bE-?STOP\b|EMERGENCY STOP|MUSHROOM", "estop"),
    (r"POWER DIST|\bPDB\b|DISTRIBUTION BLOCK", "power_distribution_block"),
    (r"DISCONNECT|\bDISC\b|ROTARY SW", "disconnect"),
    (r"OVERLOAD|\bO/?L\b|THERMAL RELAY", "overload_relay"),
    (r"CONTACTOR|\bCONT\b|MAG(NETIC)? STARTER|\bMC\b", "contactor"),
    (r"BREAKER|\bMCB\b|\bBRKR\b|\bC/?B\b", "circuit_breaker"),
    (r"FUSE ?HOLDER|FUSE BLOCK", "fuse_holder"),
    (r"\bFUSE\b|\bFU\b", "fuse"),
    (r"\bVFD\b|DRIVE|INVERTER|\bAC DRIVE", "vfd"),
    (r"TRANSFORMER|\bXFMR\b|\bXFR\b|\bCPT\b", "control_transformer"),
    (r"POWER SUPPLY|\bPSU\b|24 ?VDC SUPPLY|\bPS\b", "power_supply"),
    (r"\bCPU\b|PROCESSOR|CONTROLLER", "plc_cpu"),
    (r"I/O|INPUT MODULE|OUTPUT MODULE|DIGITAL IN|DIGITAL OUT|ANALOG IN|ANALOG OUT|RELAY OUTPUT|\bDI16\b|\bDO16|\bAI4\b|\bAO4\b|\b16DI\b|\b16DO", "plc_io_module"),
    (r"SOCKET|RELAY BASE", "relay_socket"),
    (r"RELAY|\bCR\b|ICE ?CUBE", "relay"),
    (r"SELECTOR|\bSEL\b|\bHOA\b|\bH-O-A\b", "selector_switch"),
    (r"PUSH ?BUTTON|\bPB\b|\bP\.B\.", "pushbutton"),
    (r"PILOT|INDICATOR|\bLIGHT\b|\bLAMP\b|\bLT\b|\bPL\b", "pilot_light"),
    (r"END (STOP|BARRIER|PLATE)|END ANCHOR", "terminal_accessory"),
    (r"TERMINAL|\bTB\b", "terminal_block"),
    (r"ETHERNET|SWITCH,? \d+ ?-?PORT|\bENET\b", "ethernet_switch"),
]

TAG_PREFIX_CATEGORY = {
    "DS": "disconnect", "PDB": "power_distribution_block", "CB": "circuit_breaker", "FU": "fuse",
    "K": "contactor", "M": "motor", "OL": "overload_relay", "VFD": "vfd", "T": "control_transformer",
    "PS": "power_supply", "PLC": "plc_cpu", "DI": "plc_io_module", "DO": "plc_io_module",
    "AI": "plc_io_module", "AO": "plc_io_module", "CR": "relay", "PB": "pushbutton", "ES": "estop",
    "SS": "selector_switch", "LT": "pilot_light", "PL": "pilot_light", "TB": "terminal_block",
    "ENET": "ethernet_switch", "LS": "field_device", "FS": "field_device", "PSW": "field_device",
    "PT": "field_device", "SOL": "field_device",
}

COLOR_WORDS = {"GREEN": "green", "GRN": "green", "RED": "red", "BLACK": "black", "BLK": "black",
               "BLUE": "blue", "BLU": "blue", "YELLOW": "yellow", "YEL": "yellow", "WHITE": "white",
               "WHT": "white", "AMBER": "amber", "AMB": "amber"}


def norm_pn(s: str) -> str:
    return re.sub(r"[\s\-_/]", "", s.upper())


def category_from_tag(tag: str) -> str | None:
    m = re.match(r"([A-Z]+)", tag.upper())
    if not m:
        return None
    prefix = m.group(1)
    if prefix in TAG_PREFIX_CATEGORY:
        return TAG_PREFIX_CATEGORY[prefix]
    return None


def infer_category(text: str) -> str | None:
    up = text.upper()
    for pat, cat in CATEGORY_KEYWORDS:
        if re.search(pat, up):
            return cat
    return None


def parse_specs(text: str, category: str | None = None) -> dict:
    """Pull ratings out of free text. Conservative: only what is clearly stated."""
    up = " " + text.upper().replace("²", "2") + " "
    s: dict = {}
    m = re.search(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*A(?:MPS?)?\b", up)
    if m:
        s["range"] = f"{float(m.group(1)):g}-{float(m.group(2)):g}"
        up_wo_range = up.replace(m.group(0), " ")
    else:
        up_wo_range = up
    m = re.search(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:A|AMP|AMPS)(?![A-Z0-9])", up_wo_range)
    if m:
        s["amps"] = float(m.group(1))
    m = re.search(r"(?<![\w.])(\d+(?:\.\d+)?)\s*A\s+AC-?3", up_wo_range)
    if m:
        s["amps"] = float(m.group(1))
    if category in (None, "circuit_breaker"):
        m = re.search(r"\b([BCD])\s?(\d{1,3})\b", up)
        if m and "amps" not in s and category == "circuit_breaker":
            s["amps"] = float(m.group(2))
            s["curve"] = m.group(1)
        m = re.search(r"CURVE\s*([BCD])\b|\b([BCD])-CURVE", up)
        if m:
            s["curve"] = m.group(1) or m.group(2)
    m = re.search(r"\b(\d)\s*-?\s*P(?:OLE|OLES)?\b", up)
    if m:
        s["poles"] = int(m.group(1))
    m = re.search(r"\b(\d)\s*PDT\b", up)
    if m:
        s["contacts"] = int(m.group(1))
    elif re.search(r"\bDPDT\b", up):
        s["contacts"] = 2
    m = re.search(r"(\d+)\s*V\s*(AC|DC)\b", up)
    if m:
        s["coil"] = f"{m.group(1)}V{m.group(2)}"
    m = re.search(r"(\d+(?:\.\d+)?)\s*HP\b", up)
    if m:
        s["hp"] = float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)\s*KVA\b", up)
    if m:
        s["va"] = int(float(m.group(1)) * 1000)
    m = re.search(r"(?<![\w.])(\d+)\s*VA\b", up)
    if m:
        s["va"] = int(m.group(1))
    m = re.search(r"\b(480|240|208)\s*(?:V|VAC)?\s*[-/:]\s*(?:120|24)\s*V?", up)
    if m:
        s["primary"] = int(m.group(1))
    m = re.search(r"\b(480|240)\s*(?:V|VAC)\b", up)
    if m:
        s["voltage"] = int(m.group(1))
    for w, c in COLOR_WORDS.items():
        if re.search(rf"\b{w}\b", up):
            s["color"] = c
            break
    m = re.search(r"\b(\d)\s*N\.?\s*([OC])\.?(?![A-Z])", up)
    if m:
        s["contact"] = f"{m.group(1)}N{m.group(2)}"
    elif re.search(r"\bN\.?O\.?\b", up):
        s["contact"] = "1NO"
    elif re.search(r"\bN\.?C\.?\b", up):
        s["contact"] = "1NC"
    m = re.search(r"\b(\d)\s*-?\s*POS(?:ITION)?\b", up)
    if m:
        s["positions"] = int(m.group(1))
    if re.search(r"MAINT", up):
        s["operation"] = "maintained"
    elif re.search(r"SPRING|SPR\.? RET|MOMENTARY|\bMOM\b", up):
        s["operation"] = "spring return"
    m = re.search(r"(\d+)\s*-?\s*PORT", up)
    if m:
        s["ports"] = int(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)\s*MM2", up)
    if m:
        s["size"] = f"{float(m.group(1)):g}"
    if re.search(r"\bGROUND\b|\bGND\b|\bPE\b", up):
        s["kind"] = "ground"
    m = re.search(r"TIER\s*(\d)", up)
    if m:
        s["tier"] = int(m.group(1))
    else:
        for w, t in (("BASIC", 1), ("STANDARD", 2), ("ADVANCED", 3)):
            if re.search(rf"\b{w}\b", up):
                s["tier"] = t
    io = None
    if re.search(r"\bDI\s?16\b|\b16\s?DI\b|16 ?(PT|CH|POINT)? ?DIGITAL IN|DC INPUT", up):
        io = "DI16"
    elif re.search(r"\bDO\s?16R\b|\b16\s?DOR\b|RELAY OUT", up):
        io = "DO16R"
    elif re.search(r"\bDO\s?16T\b|\b16\s?DOT\b|TRANSISTOR|DC OUTPUT|SOURCING OUT", up):
        io = "DO16T"
    elif re.search(r"\bAI\s?4\b|\b4\s?AI\b|ANALOG IN", up):
        io = "AI4"
    elif re.search(r"\bAO\s?4\b|\b4\s?AO\b|ANALOG OUT", up):
        io = "AO4"
    if io:
        s["io_type"] = io
    for w, name in MANUFACTURER_WORDS.items():
        if w in up:
            s["manufacturer"] = name
    return _coerce_for_category(s, category)


def _coerce_for_category(s: dict, category: str | None) -> dict:
    """Map generic parsed fields onto the spec names each category uses."""
    out = dict(s)
    if category in ("pilot_light",) and "coil" in out:
        out["voltage"] = out.pop("coil")
    if category == "power_supply":
        out.pop("coil", None)
        out.pop("voltage", None)
    if category == "vfd" and "voltage" not in out and "coil" in out:
        out.pop("coil")
    if category == "control_transformer":
        out.pop("amps", None)
        if "primary" not in out and out.get("voltage") in (480, 240):
            out["primary"] = out["voltage"]
    if category == "overload_relay":
        out.pop("poles", None)
    if category in ("relay", "contactor"):
        out.pop("voltage", None)
    return out


@dataclass
class SearchHit:
    part: Part
    score: float
    matched: dict = field(default_factory=dict)
    conflicts: dict = field(default_factory=dict)

    def brief(self) -> dict:
        return {
            "part_number": self.part.part_number,
            "manufacturer": self.part.manufacturer,
            "description": self.part.description,
            "unit_price": self.part.unit_price,
            "score": round(self.score, 2),
            "matched_specs": self.matched,
            "conflicting_specs": self.conflicts,
        }


def _spec_equal(cat: str, key: str, want, have) -> bool:
    if key == "coil" or key == "voltage" and isinstance(want, str):
        return str(want).replace(" ", "").upper() == str(have).replace(" ", "").upper()
    if isinstance(have, (int, float)) and not isinstance(have, bool):
        try:
            return abs(float(want) - float(have)) < 1e-6
        except (TypeError, ValueError):
            return False
    return str(want).strip().lower() == str(have).strip().lower()


class Catalog:
    def __init__(self, parts: list[Part]):
        self.parts = {p.part_number: p for p in parts}
        self._norm: dict[str, str] = {}
        for pn in self.parts:
            self._norm.setdefault(norm_pn(pn), pn)
        self._norm_keys = list(self._norm.keys())

    # ---- basic lookups
    def get(self, pn: str | None) -> Part | None:
        if not pn:
            return None
        if pn in self.parts:
            return self.parts[pn]
        real = self._norm.get(norm_pn(pn))
        return self.parts.get(real) if real else None

    def __contains__(self, pn: str) -> bool:
        return self.get(pn) is not None

    def by_category(self, cat: str) -> list[Part]:
        return [p for p in self.parts.values() if p.category == cat]

    def fuzzy_pn(self, text: str, limit: int = 5, min_score: float = 70) -> list[tuple[Part, float]]:
        key = norm_pn(text)
        if not key:
            return []
        hits = process.extract(key, self._norm_keys, scorer=fuzz.ratio, limit=limit)
        return [(self.parts[self._norm[k]], s) for k, s, _ in hits if s >= min_score]

    def find_pn_in_texts(self, texts: list[str]) -> Part | None:
        """Exact (normalized) part-number hit anywhere in the given strings."""
        for t in texts:
            for tok in re.split(r"[\s,;]+", t.strip()):
                if len(tok) >= 4 and (p := self.get(tok)):
                    return p
            if p := self.get(t.strip()):
                return p
        return None

    # ---- search
    def search(self, query: str, category: str | None = None, k: int = 8,
               specs: dict | None = None) -> list[SearchHit]:
        cat = category or infer_category(query)
        want = parse_specs(query, cat)
        if specs:
            want.update(specs)
        pool = self.by_category(cat) if cat else list(self.parts.values())
        qtokens = set(re.findall(r"[A-Z0-9]+", query.upper()))
        pn_candidates = {norm_pn(t) for t in re.split(r"[\s,;]+", query) if len(t) >= 4}
        hits: list[SearchHit] = []
        for p in pool:
            score = 0.0
            matched, conflicts = {}, {}
            for key in KEY_SPECS.get(p.category, []):
                if key in want and key in p.specs:
                    if _spec_equal(p.category, key, want[key], p.specs[key]):
                        score += 3.0
                        matched[key] = p.specs[key]
                    else:
                        score -= 3.0
                        conflicts[key] = {"wanted": want[key], "part": p.specs[key]}
            if p.category == "overload_relay" and "amps" in want and "range" not in want:
                if p.specs["lo"] <= want["amps"] <= p.specs["hi"]:
                    score += 2.0
                    matched["contains_amps"] = want["amps"]
            if p.category == "terminal_block" and "kind" not in want and p.specs.get("kind") == "feed-through":
                score += 0.5
            if "manufacturer" in want:
                score += 1.5 if p.manufacturer == want["manufacturer"] else -0.5
            dtoks = set(re.findall(r"[A-Z0-9]+", p.description.upper()))
            score += 0.15 * len(qtokens & dtoks)
            pn_sim = max((fuzz.ratio(t, norm_pn(p.part_number)) for t in pn_candidates), default=0)
            if pn_sim >= 80:
                score += (pn_sim - 70) / 10.0
            hits.append(SearchHit(p, score, matched, conflicts))
        hits.sort(key=lambda h: (-h.score, h.part.unit_price, h.part.part_number))
        return hits[:k]

    def substitutes(self, pn: str) -> list[Part]:
        p = self.get(pn)
        if not p:
            return []
        keys = KEY_SPECS.get(p.category, [])
        out = []
        for q in self.by_category(p.category):
            if q.part_number == p.part_number:
                continue
            if all(_spec_equal(p.category, k, p.specs.get(k), q.specs.get(k)) for k in keys):
                out.append(q)
        return sorted(out, key=lambda q: q.unit_price)

    def equivalents(self, category: str, specs: dict) -> list[Part]:
        keys = KEY_SPECS.get(category, [])
        return [q for q in self.by_category(category)
                if all(k in specs and _spec_equal(category, k, specs[k], q.specs.get(k)) for k in keys)]

    def price_bounds(self, category: str) -> tuple[float, float]:
        prices = [p.unit_price for p in self.by_category(category)]
        if not prices:
            return (0.0, float("inf"))
        return (min(prices), max(prices))


@lru_cache(maxsize=4)
def load_catalog(path: Path | str = CATALOG_PATH) -> Catalog:
    path = Path(path)
    if not path.exists():
        from .build import build_catalog

        build_catalog(path)
    parts = [Part(**d) for d in json.loads(path.read_text())]
    return Catalog(parts)
