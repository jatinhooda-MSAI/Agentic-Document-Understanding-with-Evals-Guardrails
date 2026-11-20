"""Final quote checks, applied to every system's output before it can leave the building.

* no part number that is not in the catalog
* price bounds per line (catalog category range) and per quote (cost per device)
* human approval: a quote is never final until a person approves it
"""

from __future__ import annotations

from ..catalog.catalog import Catalog
from ..schemas import Flag, Quote
from .events import GuardrailLog

MIN_TOTAL_PER_DEVICE = 40.0
MAX_TOTAL_PER_DEVICE = 2500.0


def check_quote(quote: Quote, catalog: Catalog, guard: GuardrailLog, n_devices: int) -> Quote:
    kept = []
    for ln in quote.lines:
        part = catalog.get(ln.part_number)
        if part is None:
            guard.hit("unknown_part_number", f"removed line {ln.part_number}")
            quote.flags.append(Flag(kind="unresolved", tags=ln.tags, part_number=ln.part_number,
                                    reason=f"{ln.part_number} is not in the catalog; line removed"))
            continue
        lo, hi = catalog.price_bounds(part.category)
        if not (lo * 0.999 <= ln.unit_cost <= hi * 1.001) or ln.unit_cost != part.unit_price:
            guard.hit("price_bounds", f"{ln.part_number} unit cost {ln.unit_cost} outside {lo}-{hi}")
            ln.unit_cost = part.unit_price
            ln.extended_sell = round(part.unit_price * ln.qty * 1.25, 2)
        kept.append(ln)
    quote.lines = kept
    if n_devices:
        per = quote.total / n_devices
        if not (MIN_TOTAL_PER_DEVICE <= per <= MAX_TOTAL_PER_DEVICE):
            guard.hit("price_bounds", f"total ${quote.total:,.2f} is ${per:,.0f} per device")
            quote.flags.append(Flag(kind="other", reason=f"Quote total ${quote.total:,.2f} is outside the expected "
                                                          f"range for {n_devices} devices; check for missed items"))
    # human approval gate: nothing is approved by software
    quote.status = "needs_review" if quote.flags else "draft"
    quote.approved_by = None
    guard.hit("human_approval", f"quote held as {quote.status} pending human approval")
    return quote


def approve(quote: Quote, approver: str) -> Quote:
    if not approver or not approver.strip():
        raise ValueError("approval needs a named person")
    quote.status = "approved"
    quote.approved_by = approver.strip()
    return quote
