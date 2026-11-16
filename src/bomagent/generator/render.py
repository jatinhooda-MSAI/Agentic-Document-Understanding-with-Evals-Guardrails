"""Render a Panel to a multi-page PDF (ANSI B, 17x11 in landscape).

Symbols are NEMA-style and drawn in a local frame (u along the wire, v across it),
so the same contact/fuse/breaker code works on horizontal ladder rungs and on
vertical power branches. The renderer also records:

* every text string drawn next to each device tag, per page (the "perfect reader"
  output used by the oracle and by perception metrics), and
* a bounding box per tag per page (layout.json, useful for debugging and zoom analysis).
"""

from __future__ import annotations

import io
import math
import random
from collections import defaultdict

import numpy as np
import pymupdf
from PIL import Image, ImageFilter

from ..schemas import BomRow
from .model import Element, LadderPage, Panel, PowerBranch, PowerElement, PowerPage

W, H = 1224.0, 792.0
M = 18.0
TB_TOP = 690.0  # title block / notes strip top
DRAW_BOTTOM = 676.0
FONT = "helv"
BOLD = "hebo"


def text_w(s: str, size: float, font: str = FONT) -> float:
    return pymupdf.get_text_length(s, fontname=font, fontsize=size)


class Canvas:
    def __init__(self, page: pymupdf.Page, page_no: int, scale: float = 1.0):
        self.page = page
        self.page_no = page_no
        self.shape = page.new_shape()
        self.s = scale
        self.boxes: dict[str, list[float]] = {}
        self.texts: dict[str, dict] = {}

    # ---- bookkeeping
    def _own(self, owner: str | None, x0: float, y0: float, x1: float, y1: float) -> None:
        if not owner:
            return
        b = self.boxes.get(owner)
        if b is None:
            self.boxes[owner] = [x0, y0, x1, y1]
        else:
            b[0], b[1], b[2], b[3] = min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1)

    def note_text(self, owner: str, s: str) -> None:
        t = self.texts.setdefault(owner, {"texts": [], "terminals": []})
        if s and s not in t["texts"]:
            t["texts"].append(s)

    def note_terminal(self, owner: str, term: str) -> None:
        t = self.texts.setdefault(owner, {"texts": [], "terminals": []})
        if term not in t["terminals"]:
            t["terminals"].append(term)

    # ---- primitives
    def line(self, p1, p2, width=0.8, dashes=None, owner=None):
        self.shape.draw_line(p1, p2)
        self.shape.finish(color=(0, 0, 0), width=width, dashes=dashes)
        self._own(owner, min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1]))

    def poly(self, pts, width=0.8, closed=False, owner=None):
        self.shape.draw_polyline(pts)
        self.shape.finish(color=(0, 0, 0), width=width, closePath=closed)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self._own(owner, min(xs), min(ys), max(xs), max(ys))

    def circle(self, c, r, width=0.8, fill=None, owner=None):
        self.shape.draw_circle(c, r)
        self.shape.finish(color=(0, 0, 0), width=width, fill=fill)
        self._own(owner, c[0] - r, c[1] - r, c[0] + r, c[1] + r)

    def rect(self, x0, y0, x1, y1, width=0.8, dashes=None, owner=None):
        self.shape.draw_rect(pymupdf.Rect(x0, y0, x1, y1))
        self.shape.finish(color=(0, 0, 0), width=width, dashes=dashes)
        self._own(owner, x0, y0, x1, y1)

    def dot(self, c, r=1.6):
        self.circle(c, r, width=0.5, fill=(0, 0, 0))

    def text(self, x, y, s, size=7.0, owner=None, anchor="left", font=FONT, rotate=0):
        if not s:
            return
        size *= self.s
        w = text_w(s, size, font)
        if rotate == 0:
            x0 = x - w / 2 if anchor == "center" else x - w if anchor == "right" else x
            self.shape.insert_text((x0, y), s, fontsize=size, fontname=font)
            self._own(owner, x0, y - size, x0 + w, y + 1)
        else:  # rotate 90: text reads bottom-to-top, (x, y) is the start of the baseline
            y0 = y + w / 2 if anchor == "center" else y
            self.shape.insert_text((x, y0), s, fontsize=size, fontname=font, rotate=90)
            self._own(owner, x - size, y0 - w, x + 1, y0)

    def commit(self):
        self.shape.commit()


# ---------------------------------------------------------------------------
# Symbols in a local frame. T(u, v) maps to page coordinates.
# ---------------------------------------------------------------------------

def frame(x: float, y: float, vertical: bool):
    if vertical:
        return lambda u, v: (x - v, y + u)
    return lambda u, v: (x + u, y + v)


def arcpts(T, cu, cv, r, a0, a1, n=14):
    return [T(cu + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
              cv + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


HALF = 12.0  # every symbol spans u in [-HALF, HALF]


def sym(cv: Canvas, kind: str, x: float, y: float, owner: str, vertical: bool = False, caption: str = ""):
    T = frame(x, y, vertical)
    L = cv.line

    def stubs(a: float):
        L(T(-HALF, 0), T(-a, 0), owner=owner)
        L(T(a, 0), T(HALF, 0), owner=owner)

    if kind in ("no", "nc", "field_no"):
        stubs(4)
        L(T(-4, -7), T(-4, 7), owner=owner)
        L(T(4, -7), T(4, 7), owner=owner)
        if kind == "nc":
            L(T(-8, 7), T(8, -7), owner=owner)
        if kind == "field_no":
            p0, p1 = T(-11, -11), T(11, 11)
            cv.rect(min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1]),
                    width=0.5, dashes="[2 2] 0", owner=owner)
    elif kind in ("coil", "pilot"):
        stubs(8)
        cv.circle(T(0, 0), 8, owner=owner)
        if kind == "pilot":
            for ang in (45, 135, 225, 315):
                a = math.radians(ang)
                L(T(10 * math.cos(a), 10 * math.sin(a)), T(13 * math.cos(a), 13 * math.sin(a)), width=0.6,
                  owner=owner)
            if caption:
                cx, cy = T(0, 0)
                cv.text(cx, cy + 2.5, caption, 7, owner=owner, anchor="center", font=BOLD)
    elif kind in ("pb_no", "pb_nc", "estop", "selector"):
        stubs(9)
        cv.circle(T(-7, 0), 2, owner=owner)
        cv.circle(T(7, 0), 2, owner=owner)
        if kind == "pb_no":
            L(T(-9, -6), T(9, -6), owner=owner)
            L(T(0, -6), T(0, -12), owner=owner)
            L(T(-3, -12), T(3, -12), owner=owner)
        elif kind == "selector":
            L(T(-7, -2), T(8, -10), owner=owner)
            cv.poly(arcpts(T, 0, -6, 9, 200, 340), width=0.5, owner=owner)
        else:
            L(T(-9, 3), T(9, 3), owner=owner)
            L(T(0, 3), T(0, -10), owner=owner)
            if kind == "estop":
                cv.poly(arcpts(T, 0, -10, 6, 180, 360), owner=owner)
            else:
                L(T(-3, -10), T(3, -10), owner=owner)
    elif kind == "fuse":
        stubs(8)
        a, b = T(-8, -3), T(8, 3)
        cv.rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), owner=owner)
        L(T(-8, 0), T(8, 0), width=0.5, owner=owner)
    elif kind == "terminal":
        stubs(3)
        cv.circle(T(0, 0), 3, owner=owner)
    elif kind == "box":
        L(T(-HALF - 10, 0), T(-22, 0), owner=owner)
        L(T(22, 0), T(HALF + 10, 0), owner=owner)
        a, b = T(-22, -10), T(22, 10)
        cv.rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), owner=owner)
        if caption:
            cx, cy = T(0, 0)
            cv.text(cx, cy + 2.2, caption, 5.5, owner=owner, anchor="center")
    elif kind == "cb":
        stubs(6)
        cv.circle(T(-6, 0), 1.6, owner=owner)
        cv.circle(T(6, 0), 1.6, owner=owner)
        cv.poly(arcpts(T, 0, 0, 7, 180, 360), owner=owner)
    elif kind == "ds":
        L(T(-HALF, 0), T(-8, 0), owner=owner)
        L(T(8, 0), T(HALF, 0), owner=owner)
        cv.circle(T(-8, 0), 1.4, owner=owner)
        cv.circle(T(8, 0), 1.4, owner=owner)
        L(T(-8, 0), T(7, -7), owner=owner)
    elif kind == "ol":
        L(T(-HALF, 0), T(-6, 0), owner=owner)
        L(T(6, 0), T(HALF, 0), owner=owner)
        cv.poly([T(-6, 0), T(-6, -4), T(-2, -4), T(-2, 4), T(2, 4), T(2, -4), T(6, -4), T(6, 0)], owner=owner)
    else:
        raise ValueError(kind)


def wrap(s: str, width_pt: float, size: float) -> list[str]:
    """Greedy word wrap using real glyph widths (long single words are kept whole)."""
    words = s.split()
    if not words:
        return [s]
    lines, cur = [], words[0]
    for w in words[1:]:
        if text_w(cur + " " + w, size) <= width_pt:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


# ---------------------------------------------------------------------------
# Page furniture
# ---------------------------------------------------------------------------


def furniture(cv: Canvas, panel: Panel, sheet: int, n_sheets: int, title: str, notes_on: bool):
    cv.rect(M, M, W - M, H - M, width=1.2)
    cv.rect(M + 6, M + 6, W - M - 6, H - M - 6, width=0.6)
    for i in range(8):
        x = M + 6 + (W - 2 * M - 12) * (i + 0.5) / 8
        cv.text(x, M + 4.5, str(i + 1), 6, anchor="center")
    for i, letter in enumerate("ABCD"):
        y = M + 6 + (H - 2 * M - 12) * (i + 0.5) / 4
        cv.text(M + 1.5, y, letter, 6)
    # title block
    x0, y0, x1, y1 = 830.0, TB_TOP, W - M - 6, H - M - 6
    cv.rect(x0, y0, x1, y1, width=0.8)
    tb = panel.title_block
    cv.text(x0 + 6, y0 + 14, tb.get("PROJECT", ""), 8, font=BOLD)
    cv.text(x0 + 6, y0 + 28, title, 7.5, font=BOLD)
    cv.line((x0, y0 + 36), (x1, y0 + 36), width=0.5)
    fields = [("DWG NO", tb.get("DWG NO", "")), ("SHEET", f"{sheet} OF {n_sheets}"), ("REV", tb.get("REV", "")),
              ("DRAWN", tb.get("DRAWN", "")), ("SCALE", tb.get("SCALE", ""))]
    for i, (k, v) in enumerate(fields):
        fx = x0 + 6 + i * (x1 - x0 - 12) / 5
        cv.text(fx, y0 + 50, k, 5)
        cv.text(fx, y0 + 62, v, 7)
    cv.line((x0, y0 + 68), (x1, y0 + 68), width=0.5)
    cv.text(x0 + 6, y0 + 78, "FICTIONAL DRAWING GENERATED FOR TESTING - NOT FOR CONSTRUCTION", 5)
    # notes
    if notes_on:
        nx0, ny0 = M + 12, TB_TOP
        cv.rect(nx0 - 4, ny0, x0 - 8, y1, width=0.5)
        cv.text(nx0, ny0 + 9, "GENERAL NOTES:", 6.5, font=BOLD)
        y = ny0 + 18
        col_w = (x0 - 8 - nx0) / 2 - 8
        col = 0
        for i, n in enumerate(panel.notes, start=1):
            for j, ln in enumerate(wrap(f"{i}. {n}", col_w, 5.5)):
                if y > y1 - 4:
                    col += 1
                    y = ny0 + 18
                cv.text(nx0 + col * (col_w + 12) + (6 if j else 0), y, ln, 5.5)
                y += 6.6


# ---------------------------------------------------------------------------
# Power pages
# ---------------------------------------------------------------------------

LEVEL_Y = {"dol": [322, 392, 452, 512, 588], "vfd": [322, 410, 512, 588], "xfmr": [322, 400]}


def device_labels(cv: Canvas, el, x: float, y: float, width: float, size: float, tag_size: float = 7.0,
                  record: bool = True):
    cv.text(x, y, el.tag, tag_size, owner=el.tag, font=BOLD)
    yy = y + 7.5 * cv.s
    for lab in el.labels:
        for ln in wrap(lab, width, size * cv.s):
            cv.text(x, yy, ln, size, owner=el.tag)
            yy += (size + 1.3) * cv.s
        if record:
            cv.note_text(el.tag, lab)
    return yy


def render_power_page(cv: Canvas, pp: PowerPage, crowded: bool):
    fs = 5.0 if crowded else 5.6
    wfs = 4.6 if crowded else 5.2
    ph = 12.0
    bus_y = [262.0, 274.0, 286.0]
    x_main = 70.0
    if pp.main:
        cv.text(x_main - 10, 58, pp.supply_text, 7, font=BOLD)
        cv.text(x_main - 10, 67, "INCOMING SUPPLY BY OTHERS", 5)
        for p in range(3):
            cv.text(x_main + p * ph, 80, f"L{p + 1}", 5.5, anchor="center")
        ds = pp.main[0]
        y_ds = 118.0
        for p in range(3):
            x = x_main + p * ph
            cv.line((x, 84), (x, y_ds - HALF), owner=None)
            sym(cv, "ds", x, y_ds, ds.tag, vertical=True)
        cv.line((x_main - 6, y_ds - 3), (x_main + 2 * ph + 6, y_ds - 3), width=0.5, dashes="[2 2] 0", owner=ds.tag)
        device_labels(cv, ds, x_main + 2 * ph + 10, y_ds - 4, 100, fs)
        y_prev = y_ds + HALF
        if len(pp.main) > 1:
            pdb = pp.main[1]
            y_pdb = 196.0
            for p in range(3):
                x = x_main + p * ph
                cv.line((x, y_prev), (x, y_pdb - 9))
                cv.text(x + wfs + 1.6, (y_prev + y_pdb - 9) / 2, pp.main_nodes[p], wfs, anchor="center", rotate=90)
            cv.text(x_main + 2 * ph + 10, (y_prev + y_pdb) / 2 + 10, pp.main_gauge_label, fs)
            cv.rect(x_main - 7, y_pdb - 9, x_main + 2 * ph + 7, y_pdb + 9, owner=pdb.tag)
            cv.text(x_main + ph, y_pdb + 2, "PDB", 5, anchor="center", owner=pdb.tag)
            device_labels(cv, pdb, x_main + 2 * ph + 10, y_pdb - 2, 100, fs)
            y_prev = y_pdb + 9
        for p in range(3):
            x = x_main + p * ph
            cv.line((x, y_prev), (x, bus_y[p]))
            cv.dot((x, bus_y[p]))
        bus_x0 = x_main
    else:
        cv.text(40, 58, "BUS CONTINUED FROM PREVIOUS SHEET", 6, font=BOLD)
        bus_x0 = 60.0
        for p in range(3):
            cv.text(bus_x0 - 18, bus_y[p] + 2, f"L{p + 1}", 5.5)
    n = len(pp.branches)
    region_x0 = 210.0
    region_x1 = W - 60.0
    sp = min(68.0 if crowded else 96.0, (region_x1 - region_x0) / max(n, 1))
    bus_x1 = region_x0 + sp * (n - 1) + 2 * ph + 4
    for p in range(3):
        cv.line((bus_x0, bus_y[p]), (bus_x1, bus_y[p]))
    for bi, br in enumerate(pp.branches):
        bx = region_x0 + bi * sp
        render_branch(cv, br, bx, bus_y, ph, sp, fs, wfs)


def render_branch(cv: Canvas, br: PowerBranch, bx: float, bus_y, ph: float, sp: float, fs: float, wfs: float):
    ys = LEVEL_Y[br.kind]
    levels = sorted({e.level for e in br.elements})
    label_x = bx + (br.n_phases - 1) * ph + 9
    label_w = sp - (br.n_phases - 1) * ph - 14
    # element vertical extents per phase
    extents: dict[tuple[int, int], tuple[float, float]] = {}
    for e in br.elements:
        y = ys[e.level]
        for p in e.phases:
            if e.symbol == "vfd":
                extents[(e.level, p)] = (y - 30, y + 30)
            elif e.symbol == "xfmr":
                extents[(e.level, p)] = (y - 14, y + 14)
            elif e.symbol == "motor":
                extents[(e.level, p)] = (y - 16, y + 16)
            elif e.symbol == "tb":
                extents[(e.level, p)] = (y - 3, y + 3)
            else:
                extents[(e.level, p)] = (y - HALF, y + HALF)
    # wires and wire numbers
    for li, L in enumerate(levels):
        for p in range(br.n_phases):
            x = bx + p * ph
            if (L, p) not in extents:
                continue
            y_top = bus_y[p] if li == 0 else extents.get((levels[li - 1], p), (0, bus_y[p]))[1]
            y_bot = extents[(L, p)][0]
            if L in br.field_levels:
                if br.elements[-1].symbol == "motor":
                    mx = bx + ph
                    tgt = (mx + (p - 1) * 8, ys[L] - 14)
                    cv.line((x, y_top), tgt, width=0.7, dashes="[3 2] 0")
                    cv.text(x - 1.0, (y_top + tgt[1]) / 2 + 4, br.seg_nodes[L][p], wfs, anchor="center", rotate=90)
                continue
            cv.line((x, y_top), (x, y_bot))
            if li == 0:
                cv.dot((x, bus_y[p]))
            cv.text(x + wfs + 1.6, (y_top + y_bot) / 2, br.seg_nodes[L][p], wfs, anchor="center", rotate=90)
    # elements
    fuse_label_y = None
    for e in br.elements:
        y = ys[e.level]
        xs = [bx + p * ph for p in e.phases]
        if e.symbol in ("cb", "contactor", "ol", "fuse"):
            kind = {"cb": "cb", "contactor": "no", "ol": "ol", "fuse": "fuse"}[e.symbol]
            for x in xs:
                sym(cv, kind, x, y, e.tag, vertical=True)
            if len(xs) > 1:
                link_y = y - 4 if e.symbol == "cb" else y
                cv.line((xs[0] - 7, link_y), (xs[-1] + 7, link_y), width=0.5, dashes="[2 2] 0", owner=e.tag)
            if e.symbol == "fuse" and br.kind == "xfmr":
                # primary fuses: stack the two label blocks to the right of the phase pair
                yy = device_labels(cv, e, label_x, fuse_label_y or (y - 14), label_w, fs)
                fuse_label_y = yy + 6
            else:
                yy = device_labels(cv, e, label_x, y - 4, label_w, fs)
            if e.symbol == "cb":
                cv.text(label_x, max(yy, y + 14) + 2, br.gauge_label, fs)
        elif e.symbol == "vfd":
            x0, x1 = xs[0] - 8, xs[-1] + 8
            cv.rect(x0, y - 30, x1, y + 30, owner=e.tag)
            cv.text((x0 + x1) / 2, y + 2, "VFD", 6, anchor="center", owner=e.tag, font=BOLD)
            for i, x in enumerate(xs):
                cv.text(x, y - 24, f"L{i + 1}", 3.8, anchor="center")
                cv.text(x, y + 28, f"T{i + 1}", 3.8, anchor="center")
            cv.note_text(e.tag, "VFD")
            device_labels(cv, e, label_x, y - 18, label_w, fs)
        elif e.symbol == "xfmr":
            x0, x1 = xs[0] - 6, xs[-1] + 6
            for i in range(4):
                cx = x0 + (x1 - x0) * (i + 0.5) / 4
                r = (x1 - x0) / 8
                cv.poly([(cx + r * math.cos(math.radians(a)), y - 10 + r * math.sin(math.radians(a)))
                         for a in range(0, 181, 15)], owner=e.tag)
                cv.poly([(cx + r * math.cos(math.radians(a)), y + 10 + r * math.sin(math.radians(a)))
                         for a in range(180, 361, 15)], owner=e.tag)
            cv.line((x0, y - 2), (x1, y - 2), width=0.6, owner=e.tag)
            cv.line((x0, y + 2), (x1, y + 2), width=0.6, owner=e.tag)
            cv.text(x0 - 1, y - 12, "H1", 3.8, anchor="right")
            cv.text(x1 + 1, y - 12, "H2", 3.8)
            cv.text(x0 - 1, y + 18, "X1", 3.8, anchor="right")
            cv.text(x1 + 1, y + 18, "X2", 3.8)
            device_labels(cv, e, label_x + 4, y - 24, label_w, fs)
            sec = br.secondary or {}
            # secondary: X2 (right) runs to neutral "2" above; X1 (left) runs under it through FU3 to "1"
            y_n = y + 40
            y_h = y + 66
            cv.line((x1, y + 14), (x1, y_n))
            cv.line((x1, y_n), (x1 + 70, y_n))
            cv.poly([(x1 + 70, y_n - 3), (x1 + 76, y_n), (x1 + 70, y_n + 3)], closed=True)
            cv.text(x1 + 79, y_n + 2, f"{sec.get('neutral', '2')}  TO CONTROL", 5)
            cv.line((x0, y + 14), (x0, y_h))
            fx = x1 + 30
            cv.line((x0, y_h), (fx - HALF, y_h))
            cv.text(x0 + 3, y_h - 3, sec.get("x1", "X1"), wfs)
            fe = sec.get("fuse_el")
            if fe is not None:
                sym(cv, "fuse", fx, y_h, fe.tag)
                device_labels(cv, fe, fx - 10, y_h + 14, 60, fs)
            cv.line((fx + HALF, y_h), (x1 + 70, y_h))
            cv.poly([(x1 + 70, y_h - 3), (x1 + 76, y_h), (x1 + 70, y_h + 3)], closed=True)
            cv.text(x1 + 79, y_h + 2, f"{sec.get('hot', '1')}  TO CONTROL", 5)
            cv.text(x0 + 3, y_h + 44, "#14 AWG", fs)
        elif e.symbol == "tb":
            for i, x in enumerate(xs):
                cv.circle((x, y), 3, owner=e.tag)
                cv.text(x - 3.6, y - 3.2, e.terminals[i], 4.4, anchor="right", owner=e.tag)
                cv.note_terminal(e.tag, e.terminals[i])
            cv.text(label_x, y + 2, e.tag, 6.2, owner=e.tag, font=BOLD)
        elif e.symbol == "motor":
            mx = bx + ph
            cv.circle((mx, y), 16, owner=e.tag)
            cv.text(mx, y + 3, "M", 9, anchor="center", owner=e.tag, font=BOLD)
            device_labels(cv, e, mx + 20, y - 8, label_w - 6, fs)
    if br.comment:
        cv.text(bx + ph, 640, br.comment, 5, anchor="center")
    if br.deleted:  # revision: the whole branch is crossed out
        x0, x1 = bx - 12, bx + (br.n_phases - 1) * ph + 12
        cv.line((x0, 300), (x1, 615), width=1.4)
        cv.line((x1, 300), (x0, 615), width=1.4)
        cv.text((x0 + x1) / 2, 296, "DELETED - REV B", 6.5, anchor="center", font=BOLD)


# ---------------------------------------------------------------------------
# Ladder pages
# ---------------------------------------------------------------------------


def render_ladder_page(cv: Canvas, lp: LadderPage, crowded: bool, rung_start: int, xref: dict[str, list[int]]):
    fs = 4.9 if crowded else 5.6
    wfs = 4.7 if crowded else 5.4
    pitch = 38.0 if crowded else 46.0
    par_extra = 17.0 if crowded else 21.0
    cols = 2 if crowded else 1
    x_regions = [(40.0, 600.0), (622.0, 1186.0)] if cols == 2 else [(40.0, 1186.0)]
    y_top = 62.0
    y0 = y_top + (64.0 if lp.rail_device or lp.feed_device else 40.0)
    y_max = DRAW_BOTTOM - 10
    # assign rungs to columns
    placements = []
    col, y = 0, y0
    for r in lp.rungs:
        h = pitch + (par_extra if any(e.parallel for e in r.elements) else 0)
        if y + h > y_max and col + 1 < cols:
            col, y = col + 1, y0
        placements.append((r, col, y))
        y += h
    col_bottom = defaultdict(float)
    for r, c, yy in placements:
        col_bottom[c] = max(col_bottom[c], yy + 8)
    rung_no = rung_start
    used_cols = sorted({c for _, c, _ in placements}) or [0]
    for ci in used_cols:
        cx0, cx1 = x_regions[ci]
        has_mod_r = bool(lp.module_right)
        has_mod_l = bool(lp.module_left)
        left_x = cx0 + (95 if has_mod_l else 42)
        right_x = cx1 - (150 if has_mod_r else 95)
        bottom = col_bottom.get(ci, y0 + 10)
        if ci == 0 and lp.supply_from:
            cv.text(left_x + 12, y_top - 3, lp.supply_from, 5.5)
        # rails
        if lp.left_node:
            top = y_top
            if ci == 0 and lp.rail_device is not None:
                es = lp.rail_device
                cv.text(left_x - 4, top - 3, "1", 7, anchor="right", font=BOLD)
                cv.line((left_x, top), (left_x, top + 25 - HALF))
                sym(cv, es.symbol, left_x, top + 25, es.tag, vertical=True)
                cv.text(left_x + 16, top + 22, es.tag, 7, owner=es.tag, font=BOLD)
                yy = top + 29
                for lab in es.labels:
                    cv.text(left_x + 16, yy, lab, fs, owner=es.tag)
                    cv.note_text(es.tag, lab)
                    yy += fs + 1.5
                cv.line((left_x, top + 25 + HALF), (left_x, bottom))
                cv.text(left_x - 4, top + 50, lp.left_node, 7, anchor="right", font=BOLD)
            elif ci == 0 and lp.feed_device is not None:
                fd = lp.feed_device
                cv.text(left_x - 4, top - 3, "L", 7, anchor="right", font=BOLD)
                cv.text(right_x + 4, top - 3, "N", 7, font=BOLD)
                for x in (left_x, right_x):
                    cv.line((x, top), (x, top + 25 - HALF))
                    sym(cv, "cb", x, top + 25, fd.tag, vertical=True)
                    cv.line((x, top + 25 + HALF), (x, bottom))
                cv.line((left_x + 6, top + 21), (right_x - 6, top + 21), width=0.5, dashes="[2 3] 0", owner=fd.tag)
                cv.text(left_x + 14, top + 16, fd.tag, 7, owner=fd.tag, font=BOLD)
                xx = left_x + 34
                for lab in fd.labels:
                    cv.text(xx, top + 16, lab, fs, owner=fd.tag)
                    cv.note_text(fd.tag, lab)
                    xx += text_w(lab, fs) + 8
                cv.text(left_x - 4, top + 50, lp.left_node, 7, anchor="right", font=BOLD)
                cv.text(right_x + 4, top + 50, lp.right_node, 7, font=BOLD)
                if lp.gauge_note:
                    cv.text(left_x + 14, top + 44, lp.gauge_note, fs)
            else:
                cv.text(left_x, top - 3, lp.left_node, 7, anchor="center", font=BOLD)
                cv.line((left_x, top), (left_x, bottom))
        if lp.right_node and not (ci == 0 and lp.feed_device is not None):
            cv.text(right_x, y_top - 3, lp.right_node, 7, anchor="center", font=BOLD)
            cv.line((right_x, y_top), (right_x, bottom))
        # module boxes
        col_rungs = [(r, yy) for r, c, yy in placements if c == ci]
        if lp.module_right and col_rungs:
            mx0, mx1 = right_x, right_x + 58
            cv.rect(mx0, col_rungs[0][1] - 18, mx1, col_rungs[-1][1] + 14, owner=lp.module_right)
            cv.text((mx0 + mx1) / 2, col_rungs[0][1] - 22, lp.module_right, 7, anchor="center",
                    owner=lp.module_right, font=BOLD)
        if lp.module_left and col_rungs:
            mx0, mx1 = left_x - 58, left_x
            cv.rect(mx0, col_rungs[0][1] - 18, mx1, col_rungs[-1][1] + 14, owner=lp.module_left)
            cv.text((mx0 + mx1) / 2, col_rungs[0][1] - 22, lp.module_left, 7, anchor="center",
                    owner=lp.module_left, font=BOLD)
        for r, yy in col_rungs:
            render_rung(cv, r, yy, left_x, right_x, cx0, cx1, rung_no, fs, wfs, par_extra, lp, xref)
            rung_no += 1
    return rung_no


def rung_positions(n: int, left_x: float, right_x: float, last_is_load: bool) -> list[float]:
    if n == 0:
        return []
    if last_is_load:
        xl = right_x - 34
        if n == 1:
            return [xl]
        start, end = left_x + 46, xl - 70
        step = min(92.0, (end - start) / max(n - 2, 1)) if n > 2 else 0
        return [start + i * step for i in range(n - 1)] + [xl]
    start = left_x + 46
    step = min(92.0, (right_x - 46 - start) / max(n - 1, 1))
    return [start + i * step for i in range(n)]


def render_rung(cv: Canvas, r, y: float, left_x: float, right_x: float, cx0: float, cx1: float, rung_no: int,
                fs: float, wfs: float, par_extra: float, lp: LadderPage, xref: dict[str, list[int]]):
    els = r.elements
    loads = ("coil", "pilot", "box")
    last_is_load = bool(els) and els[-1].symbol in loads and not lp.module_right
    xs = rung_positions(len(els), left_x, right_x, last_is_load)
    cv.text(cx0 + 2, y + 2, str(rung_no), 6)
    # wire segments between elements
    halfs = [HALF + (10 if e.symbol == "box" else 0) for e in els]
    pts = [left_x] + [v for x, h in zip(xs, halfs) for v in (x - h, x + h)] + [right_x]
    for i in range(0, len(pts), 2):
        cv.line((pts[i], y), (pts[i + 1], y))
        if i == 0 and lp.left_node:
            cv.dot((left_x, y))
        if i + 2 == len(pts) and lp.right_node:
            cv.dot((right_x, y))
    # wire numbers on intermediate nodes (and the module-side node)
    for k in range(1, len(els)):
        mx = (xs[k - 1] + halfs[k - 1] + xs[k] - halfs[k]) / 2
        cv.text(mx, y - 4, r.nodes[k], wfs, anchor="center")
    if lp.module_right and els:
        cv.text((xs[-1] + halfs[-1] + right_x) / 2, y - 4, r.nodes[-1], wfs, anchor="center")
        cv.text(right_x + 4, y + 2, r.module_term or "", 5.5)
    if lp.module_left and els:
        cv.text((left_x + xs[0] - halfs[0]) / 2, y - 4, r.nodes[0], wfs, anchor="center")
        cv.text(left_x - 4, y + 2, r.module_term or "", 5.5, anchor="right")
    if not els and lp.left_node and lp.right_node:
        pass
    for el, x in zip(els, xs):
        sym(cv, el.symbol, x, y, el.tag, caption=el.caption)
        if el.caption and el.symbol in ("box", "pilot"):
            cv.note_text(el.tag, el.caption)
        if el.symbol == "terminal":
            cv.text(x, y - 6, el.tag, 5.2, anchor="center", owner=el.tag, font=BOLD)
            cv.text(x, y + 10, el.term or "", 5, anchor="center", owner=el.tag)
            cv.note_terminal(el.tag, el.term or "")
            continue
        top_off = 16 if el.symbol in ("pb_no", "pb_nc", "estop", "selector", "pilot", "box") else 12
        cv.text(x, y - top_off, el.tag, 6.6, anchor="center", owner=el.tag, font=BOLD)
        ly = y + (par_extra + 14 if el.parallel else 15)
        slot = 84.0
        for lab in el.labels:
            for ln in wrap(lab, slot, fs):
                cv.text(x, ly, ln, fs, anchor="center", owner=el.tag)
                ly += fs + 1.2
            cv.note_text(el.tag, lab)
        if el.symbol == "coil" and xref.get(el.tag):
            cv.text(x + 14, y + 9, ",".join(str(n) for n in xref[el.tag]), 4.4)
        if el.parallel is not None:
            p = el.parallel
            xa, xb = x - HALF - 5, x + HALF + 5
            yp = y + par_extra
            cv.dot((xa, y))
            cv.dot((xb, y))
            cv.line((xa, y), (xa, yp))
            cv.line((xb, y), (xb, yp))
            cv.line((xa, yp), (x - HALF, yp))
            cv.line((x + HALF, yp), (xb, yp))
            sym(cv, p.symbol, x, yp, p.tag)
            cv.text(xb + 3, yp + 2, p.tag, 6.0, owner=p.tag, font=BOLD)
    if r.comment:
        cx = (right_x + 64) if lp.module_right else right_x + 8
        cv.text(cx, y + 2, r.comment, 5)
    if r.deleted:  # revision: rung struck through
        cv.line((left_x + 8, y - 5), (right_x - 8, y + 5), width=1.2)
        cv.line((left_x + 8, y + 5), (right_x - 8, y - 5), width=1.2)
        cx = (right_x + 64) if lp.module_right else right_x + 8
        cv.text(cx, y + 9, "DELETED - REV B", 5.5, font=BOLD)


# ---------------------------------------------------------------------------
# BOM page
# ---------------------------------------------------------------------------


def render_bom(cv: Canvas, rows: list[BomRow]):
    cols = [("ITEM", 34), ("QTY", 34), ("TAG(S)", 150), ("DESCRIPTION", 360), ("MANUFACTURER", 140),
            ("PART NUMBER", 150)]
    x0, y = 60.0, 70.0
    cv.text(x0, y - 16, "BILL OF MATERIALS", 10, font=BOLD)
    xs = [x0]
    for _, w in cols:
        xs.append(xs[-1] + w)
    cv.rect(xs[0], y - 10, xs[-1], y + 4, width=0.8)
    for (name, _), x in zip(cols, xs):
        cv.text(x + 3, y, name, 6.5, font=BOLD)
    y += 4
    for r in rows:
        cells = [str(r.item), str(r.qty), ", ".join(r.tags), r.description, r.manufacturer, r.part_number]
        wrapped = [wrap(c, w - 6, 6.2) for c, (_, w) in zip(cells, cols)]
        h = max(len(c) for c in wrapped) * 7.6 + 4
        if y + h > DRAW_BOTTOM:
            break
        cv.rect(xs[0], y, xs[-1], y + h, width=0.4)
        for lines, x in zip(wrapped, xs):
            for j, ln in enumerate(lines):
                cv.text(x + 3, y + 8 + j * 7.6, ln, 6.2)
        y += h
    for x in xs[1:-1]:
        cv.line((x, 60), (x, y), width=0.4)


# ---------------------------------------------------------------------------
# Whole document
# ---------------------------------------------------------------------------


def coil_xref(panel: Panel) -> tuple[dict[str, list[int]], list[int]]:
    """Rung numbers of every contact, keyed by tag; plus the first rung number of each ladder page."""
    xref: dict[str, list[int]] = defaultdict(list)
    starts = []
    page_no = len(panel.power_pages) + 1
    for lp in panel.ladder_pages:
        start = page_no * 100 + 1
        starts.append(start)
        for i, r in enumerate(lp.rungs):
            for el in r.elements:
                for e in [el] + ([el.parallel] if el.parallel else []):
                    if e.symbol in ("no", "nc"):
                        xref[e.tag].append(start + i)
        page_no += 1
    return xref, starts


def render_panel(panel: Panel, bom_rows: list[BomRow], path) -> tuple[dict, dict]:
    """Write the PDF. Returns (page_texts, layout) where page_texts[(tag, page)] = {texts, terminals}."""
    doc = pymupdf.open()
    n_sheets = len(panel.power_pages) + len(panel.ladder_pages) + (1 if panel.bom else 0)
    scale = 0.92 if panel.crowded else 1.0
    page_texts: dict[tuple[str, int], dict] = {}
    layout: dict[str, dict] = {}
    xref, starts = coil_xref(panel)
    sheet = 0

    def new_canvas(title: str):
        nonlocal sheet
        sheet += 1
        page = doc.new_page(width=W, height=H)
        cv = Canvas(page, sheet, 1.0)
        furniture(cv, panel, sheet, n_sheets, title, notes_on=True)
        cv.s = scale
        return cv

    def done(cv: Canvas):
        cv.commit()
        for tag, info in cv.texts.items():
            page_texts[(tag, cv.page_no)] = info
        for tag in cv.boxes:
            page_texts.setdefault((tag, cv.page_no), {"texts": [], "terminals": []})
        layout[str(cv.page_no)] = {t: [round(v, 1) for v in b] for t, b in cv.boxes.items()}

    for pp in panel.power_pages:
        cv = new_canvas(pp.title)
        render_power_page(cv, pp, panel.crowded)
        done(cv)
    for lp, start in zip(panel.ladder_pages, starts):
        cv = new_canvas(lp.title)
        cv.text(40, 42, lp.title, 9, font=BOLD)
        render_ladder_page(cv, lp, panel.crowded, start, xref)
        done(cv)
    if panel.bom:
        cv = new_canvas("BILL OF MATERIALS")
        render_bom(cv, bom_rows)
        done(cv)
    # drop the title-block/notes pseudo owners
    page_texts = {k: v for k, v in page_texts.items() if k[0]}
    if panel.scanned:
        doc = scan_effect(doc, panel.seed, hard=panel.scan_hard, rotate_page=panel.rotate_page)
    doc.save(str(path), garbage=3, deflate=True)
    doc.close()
    return page_texts, layout


def scan_effect(doc: pymupdf.Document, seed: int, dpi: int = 170, hard: bool = False,
                rotate_page: int | None = None) -> pymupdf.Document:
    """Rasterize every page and degrade it like a photocopy/scan: skew, blur, speckle.

    ``hard`` (v2) scans at lower resolution with more skew, blur and noise; ``rotate_page`` is a
    1-based page that was fed through the scanner sideways.
    """
    rng = random.Random(seed)
    if hard:
        dpi = 115
    out = pymupdf.open()
    for page in doc:
        pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
        img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
        angle = rng.uniform(-1.5, 1.5) if hard else rng.uniform(-0.7, 0.7)
        img = img.rotate(angle, resample=Image.BICUBIC, expand=False, fillcolor=255)
        img = img.filter(ImageFilter.GaussianBlur(radius=0.9 if hard else 0.6))
        arr = np.asarray(img).astype(np.float32)
        nrng = np.random.default_rng(seed * 100 + page.number)
        arr += nrng.normal(0, 22 if hard else 14, arr.shape)
        speck = nrng.random(arr.shape) < (0.003 if hard else 0.0015)
        arr[speck] = 40
        arr = np.clip(arr * 1.05 + 6, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr)
        w, h = page.rect.width, page.rect.height
        if rotate_page == page.number + 1:
            img = img.rotate(90, expand=True)
            w, h = h, w
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=65 if hard else 72, optimize=True)
        p = out.new_page(width=w, height=h)
        p.insert_image(p.rect, stream=buf.getvalue())
    return out
