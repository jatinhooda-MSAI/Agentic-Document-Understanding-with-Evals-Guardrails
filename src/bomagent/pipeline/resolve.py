"""Deterministic part resolution: exact part number, BOM, fuzzy part number, spec search.

This is what a fixed pipeline does. It never looks at context (motor sizes, other
devices, notes beyond the preferred manufacturer) and never asks for help, so when
the drawing is ambiguous it guesses.
"""

from __future__ import annotations

import re

from ..catalog.catalog import Catalog, category_from_tag
from ..schemas import PART_CATEGORIES, WorkingDevice
from .state import DrawingState

PN_TOKEN = re.compile(r"^(?=.*\d)(?=.*[A-Z])[A-Z0-9][A-Z0-9.\-/]{3,}$")


def part_category(dev: WorkingDevice) -> str | None:
    if dev.device_type in PART_CATEGORIES:
        return dev.device_type
    c = category_from_tag(dev.tag)
    return c if c in PART_CATEGORIES else None


def pn_tokens(texts: list[str]) -> list[str]:
    out = []
    for t in texts:
        for tok in re.split(r"[\s,;]+", t.upper()):
            tok = tok.strip(".:()")
            if PN_TOKEN.match(tok) and not re.fullmatch(r"\d+(\.\d+)?(A|V|VA|HP|AWG|MM2)?", tok):
                out.append(tok)
    return out


def resolve_device(dev: WorkingDevice, catalog: Catalog, st: DrawingState) -> None:
    if dev.scope == "field":
        dev.method, dev.confidence = "field", 1.0
        return
    cat = part_category(dev)
    texts = list(dev.texts)
    # 1. exact part number printed next to the device
    p = catalog.find_pn_in_texts(texts)
    if p:
        dev.part_number, dev.confidence, dev.method = p.part_number, 1.0, "exact_pn"
        return
    # 2. part number from the BOM row that lists this tag
    if dev.bom_part_number and (p := catalog.get(dev.bom_part_number)):
        dev.part_number, dev.confidence, dev.method = p.part_number, 1.0, "bom_pn"
        return
    # 3. near-miss part number (OCR-style misread)
    tokens = [t for t in pn_tokens(texts + ([dev.bom_part_number] if dev.bom_part_number else []))
              if t not in st.devices and not re.match(r"^[A-Z]{1,4}\d{1,3}-\w+$", t)]  # tags are not PNs
    best = None
    for tok in tokens:
        for part, score in catalog.fuzzy_pn(tok, limit=3, min_score=85):
            if cat and part.category != cat:
                continue
            if best is None or score > best[1]:
                best = (part, score)
    if best:
        dev.part_number, dev.confidence, dev.method = best[0].part_number, round(0.8 * best[1] / 100, 2), "fuzzy_pn"
        dev.candidates = [best[0].part_number]
        return
    # 4. spec search on the description text
    query = " ".join(texts + ([dev.bom_description] if dev.bom_description else []))
    if st.preferred_manufacturer:
        query += " " + st.preferred_manufacturer.split()[0].upper()
    if cat:
        hits = catalog.search(query, cat, k=5)
        if hits and hits[0].matched:
            top = hits[0]
            tied = [h for h in hits if abs(h.score - top.score) < 1e-6]
            dev.part_number = top.part.part_number
            dev.confidence = 0.6 if len(tied) == 1 else 0.4
            dev.method = "spec_search"
            dev.candidates = [h.part.part_number for h in hits]
            return
        if hits:
            dev.candidates = [h.part.part_number for h in hits]
    dev.part_number, dev.confidence, dev.method = None, 0.0, "unresolved"


def resolve_all(st: DrawingState, catalog: Catalog) -> None:
    for d in st.sorted_devices():
        resolve_device(d, catalog, st)
