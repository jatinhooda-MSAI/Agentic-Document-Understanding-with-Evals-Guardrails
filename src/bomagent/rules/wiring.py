"""Wire length and termination estimate from the netlist plus the layout.

Each wire number is one electrical node. Its in-panel terminals are daisy-chained
(nearest neighbour), and each hop is a Manhattan run through duct plus a service
loop. Hops to door devices add a hinge loop. Field wiring is out of scope.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import tables as T
from .layout import Layout

HINGE_LOOP_MM = 457.0  # 18" extra for wires crossing to the door


@dataclass
class NodeIn:
    wire_number: str
    gauge: str
    tags: list[str]


@dataclass
class WireEstimate:
    ft_by_gauge: dict[str, float]
    terminations: int
    hops: int
    per_node: dict[str, float]


def _point(layout: Layout, ref: str):
    if ref in layout.points:
        return layout.points[ref]
    base = ref.split("-")[0] if "-" in ref else None
    if base and base in layout.points:
        return layout.points[base]
    return None


def estimate_wiring(nodes: list[NodeIn], layout: Layout) -> WireEstimate:
    ft: dict[str, float] = {}
    per_node: dict[str, float] = {}
    hops_total = 0
    for n in nodes:
        refs = []
        for t in dict.fromkeys(n.tags):  # dedupe, keep order
            if _point(layout, t) is not None:
                refs.append(t)
        if len(refs) < 2:
            continue
        pts = {r: _point(layout, r) for r in refs}
        start = min(refs, key=lambda r: (pts[r][0] + pts[r][1], r))
        chain, left = [start], set(refs) - {start}
        while left:
            last = pts[chain[-1]]
            nxt = min(left, key=lambda r: (abs(pts[r][0] - last[0]) + abs(pts[r][1] - last[1]), r))
            chain.append(nxt)
            left.remove(nxt)
        length_mm = 0.0
        for a, b in zip(chain, chain[1:]):
            (x1, y1), (x2, y2) = pts[a], pts[b]
            length_mm += abs(x1 - x2) + abs(y1 - y2) + T.SERVICE_LOOP_MM
            base_a, base_b = a.split("-")[0], b.split("-")[0]
            if (a in layout.door_tags or base_a in layout.door_tags) != (b in layout.door_tags or base_b in layout.door_tags):
                length_mm += HINGE_LOOP_MM
        hops = len(chain) - 1
        hops_total += hops
        feet = length_mm / 304.8
        per_node[n.wire_number] = round(feet, 2)
        ft[n.gauge] = ft.get(n.gauge, 0.0) + feet
    return WireEstimate({g: round(v, 2) for g, v in ft.items()}, hops_total * T.TERMINATIONS_PER_HOP,
                        hops_total, per_node)
