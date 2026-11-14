"""In-memory description of one panel drawing, shared by the spec sampler and the renderer."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Element:
    """One symbol occurrence on a ladder rung (horizontal)."""

    symbol: str  # no | nc | coil | pilot | pb_no | pb_nc | estop | selector | fuse | terminal | box | field_no
    tag: str
    labels: list[str] = field(default_factory=list)  # text printed under the symbol
    term: str | None = None  # terminal number (terminal elements)
    parallel: "Element | None" = None  # e.g. a seal-in contact drawn under this element
    caption: str = ""  # text inside a box / letter inside a pilot light


@dataclass
class Rung:
    elements: list[Element]
    nodes: list[str]  # len(elements)+1 wire numbers; nodes[0]/nodes[-1] are the end nodes
    comment: str = ""
    module_term: str | None = None  # I/O address at a module end, e.g. "I3"
    deleted: bool = False  # struck through by a drawing revision


@dataclass
class LadderPage:
    title: str
    left_node: str  # rail node name ("1", "+24") or "" when the left end is a module
    right_node: str
    rungs: list[Rung]
    gauge_note: str = ""
    module_left: str | None = None  # DO module tag drawn as the left end
    module_right: str | None = None  # DI/AI module tag drawn as the right end
    module_labels: list[str] = field(default_factory=list)
    rail_device: Element | None = None  # e.g. E-stop in the left rail
    rail_device_node: str | None = None  # node below the rail device
    supply_from: str = ""  # cross reference text at the top of the rails
    feed_device: Element | None = None  # e.g. main breaker feeding both rails (single-phase panels)


@dataclass
class PowerElement:
    symbol: str  # ds | pdb | cb | contactor | ol | fuse | vfd | xfmr | tb | motor
    tag: str
    level: int = 0  # vertical position within the branch (0 = top)
    phases: list[int] = field(default_factory=lambda: [0, 1, 2])  # phase slots it occupies
    labels: list[str] = field(default_factory=list)
    terminals: list[str] = field(default_factory=list)  # tb only, one per phase slot


@dataclass
class PowerBranch:
    index: int
    kind: str  # dol | vfd | xfmr
    n_phases: int
    elements: list[PowerElement]
    seg_nodes: list[list[str]]  # seg_nodes[L][p]: wire number of phase p above level L
    gauge_label: str
    field_levels: set[int] = field(default_factory=set)  # levels whose segment above is field wiring
    comment: str = ""
    secondary: dict | None = None  # transformer secondary drawing info
    deleted: bool = False  # crossed out by a drawing revision


@dataclass
class PowerPage:
    title: str
    supply_text: str
    main: list[PowerElement]  # DS1, optional PDB1
    main_nodes: list[str]  # wire numbers DS1 -> PDB1
    main_gauge_label: str
    branches: list[PowerBranch]
    continued: bool = False


@dataclass
class Panel:
    drawing_id: str
    archetype: str
    seed: int
    style: str
    crowded: bool
    scanned: bool
    preferred_mfr: str  # code: OV / TW / QA
    voltage: int
    title_block: dict[str, str]
    notes: list[str]
    power_pages: list[PowerPage] = field(default_factory=list)
    ladder_pages: list[LadderPage] = field(default_factory=list)
    bom: bool = False
    scan_hard: bool = False  # heavier degradation (v2)
    rotate_page: int | None = None  # a page scanned sideways (v2)
    revision: str | None = None  # revision note text shown in the title block
