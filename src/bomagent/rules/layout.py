"""Backplate layout and enclosure selection (deterministic shelf packing).

Devices are packed left-to-right into DIN rows separated by wire duct, in
power-flow order. The smallest standard enclosure whose subpanel holds every
row (with 20% spare per row) and whose door holds the operators wins. The
resulting device positions feed the wire-length estimate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..schemas import Part
from . import tables as T

MOUNT_ORDER = [
    "disconnect", "power_distribution_block", "control_transformer", "fuse", "circuit_breaker",
    "contactor", "overload_relay", "vfd", "power_supply", "plc_cpu", "plc_io_module", "relay",
    "ethernet_switch", "terminal_block",
]


def natural_key(tag: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", tag)]


@dataclass
class Mountable:
    tag: str
    category: str
    width: float
    height: float
    mount: str  # din | panel | door
    terminals: list[str] = field(default_factory=list)
    terminal_pitch: float = 0.0


@dataclass
class Placement:
    tag: str
    x: float  # center, mm from subpanel top-left
    y: float
    width: float
    height: float
    row: int


@dataclass
class Layout:
    enclosure: tuple[int, int, int] | None
    fits: bool
    placements: dict[str, Placement]
    points: dict[str, tuple[float, float]]  # tag or terminal ref -> (x, y)
    door_tags: set[str]
    din_rail_ft: float
    duct_ft: float
    rows: int
    reason: str = ""


def mountable_for(tag: str, category: str, part: Part | None, accessories: list[Part],
                  terminals: list[str] | None = None, fallback: Part | None = None) -> Mountable | None:
    p = part or fallback
    if p is None:
        return None
    mount = p.mount
    w, h = p.width_mm, p.height_mm
    for a in accessories:  # sockets and fuse holders carry the footprint
        if a.mount == "din" and a.width_mm > 0:
            w, h, mount = max(w, a.width_mm), max(h, a.height_mm), "din"
    if category == "terminal_block" and terminals:
        pitch = p.width_mm
        w = pitch * len(terminals) + 2 * 9.0 + 1.0
        return Mountable(tag, category, w, h, "din", list(terminals), pitch)
    if mount in ("none",) or w <= 0:
        if mount == "door":
            return Mountable(tag, category, 0, 0, "door")
        return None
    return Mountable(tag, category, w, h, mount)


def _order(items: list[Mountable]) -> list[Mountable]:
    def key(m: Mountable):
        idx = MOUNT_ORDER.index(m.category) if m.category in MOUNT_ORDER else len(MOUNT_ORDER)
        return (idx, natural_key(m.tag))

    return sorted(items, key=key)


def _pack(items: list[Mountable], usable_w: float, usable_h: float):
    """Shelf packing. Returns (placements, terminal points, rows) or None if it does not fit."""
    row_limit = usable_w * (1 - T.SPARE_CAPACITY)
    rows: list[dict] = []

    def new_row() -> dict:
        r = {"x": 0.0, "h": 0.0, "din": False, "items": []}
        rows.append(r)
        return r

    def place(row: dict, m: Mountable, width: float, chunk: list[str]) -> None:
        row["items"].append((m, row["x"], width, chunk))
        row["x"] += width + T.DEVICE_GAP_MM
        row["h"] = max(row["h"], m.height)
        row["din"] = row["din"] or m.mount == "din"

    cur = new_row()
    for m in items:
        if m.terminals and m.width > row_limit:
            # A strip longer than one row: split it across rows.
            remaining = list(m.terminals)
            while remaining:
                fit_n = int((row_limit - cur["x"] - 19.0) // m.terminal_pitch)
                if fit_n <= 0:
                    cur = new_row()
                    continue
                chunk, remaining = remaining[:fit_n], remaining[fit_n:]
                place(cur, m, len(chunk) * m.terminal_pitch + 19.0, chunk)
                if remaining:
                    cur = new_row()
            continue
        if m.width > row_limit:
            return None  # a single device wider than the subpanel
        if cur["x"] + m.width > row_limit and cur["items"]:
            cur = new_row()
        place(cur, m, m.width, list(m.terminals))
    rows = [r for r in rows if r["items"]]

    placements: dict[str, Placement] = {}
    terminal_pts: dict[str, tuple[float, float]] = {}
    y = T.DUCT_WIDTH_MM
    for r_i, row in enumerate(rows):
        for m, x0, w, chunk in row["items"]:
            cx = T.DUCT_WIDTH_MM + x0 + w / 2
            cy = y + row["h"] / 2
            placements.setdefault(m.tag, Placement(m.tag, cx, cy, w, m.height, r_i))
            for j, t in enumerate(chunk):
                tx = T.DUCT_WIDTH_MM + x0 + 10.0 + (j + 0.5) * m.terminal_pitch
                terminal_pts[f"{m.tag}-{t}"] = (tx, cy)
        y += row["h"] + T.DUCT_WIDTH_MM
    if y > usable_h:
        return None
    return placements, terminal_pts, rows


def plan_layout(items: list[Mountable]) -> Layout:
    panel_items = _order([m for m in items if m.mount in ("din", "panel")])
    door_items = [m for m in items if m.mount == "door"]
    for h_in, w_in, d_in in T.ENCLOSURE_SIZES:
        sub_w = (w_in - T.SUBPANEL_MARGIN_IN) * 25.4
        sub_h = (h_in - T.SUBPANEL_MARGIN_IN) * 25.4
        usable_w = sub_w - 2 * T.DUCT_WIDTH_MM
        door_area = h_in * w_in * 25.4 * 25.4 * T.DOOR_USABLE_FRACTION
        if len(door_items) * T.DOOR_DEVICE_AREA_MM2 > door_area:
            continue
        packed = _pack(panel_items, usable_w, sub_h)
        if packed is None:
            continue
        placements, terminal_pts, rows = packed
        return _finish(placements, terminal_pts, rows, door_items, (h_in, w_in, d_in), True, sub_w, sub_h)
    # nothing fits: report the largest enclosure, unfitted
    h_in, w_in, d_in = T.ENCLOSURE_SIZES[-1]
    sub_w = (w_in - T.SUBPANEL_MARGIN_IN) * 25.4
    sub_h = (h_in - T.SUBPANEL_MARGIN_IN) * 25.4
    packed = _pack(panel_items, sub_w - 2 * T.DUCT_WIDTH_MM, float("inf"))
    placements, terminal_pts, rows = packed if packed else ({}, {}, [])
    lay = _finish(placements, terminal_pts, rows, door_items, (h_in, w_in, d_in), False, sub_w, sub_h)
    lay.reason = "devices do not fit the largest standard enclosure"
    return lay


def _finish(placements, terminal_pts, rows, door_items, size, fits, sub_w, sub_h) -> Layout:
    points: dict[str, tuple[float, float]] = {t: (p.x, p.y) for t, p in placements.items()}
    points.update(terminal_pts)
    # Door devices: a grid across the top of the door, mapped into subpanel coords.
    cols = max(1, int((sub_w - 100) // 60))
    for i, m in enumerate(sorted(door_items, key=lambda d: natural_key(d.tag))):
        points[m.tag] = (50 + 60 * (i % cols), 80 + 70 * (i // cols))
    din_rows = sum(1 for r in rows if r["din"])
    usable_w = sub_w - 2 * T.DUCT_WIDTH_MM
    din_ft = din_rows * usable_w / 304.8
    duct_ft = (2 * sub_h + (len(rows) + 1) * usable_w) / 304.8
    return Layout(size, fits, placements, points, {m.tag for m in door_items}, round(din_ft, 2),
                  round(duct_ft, 2), len(rows))
