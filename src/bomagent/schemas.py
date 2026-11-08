"""Shared data models.

Three families of models live here:

* Catalog models (``Part``): what can be bought and priced.
* Answer-key models (``TrueDevice``, ``WireNode``, ``AnswerKey``): the exact truth the
  drawing generator starts from. The pipeline never sees these.
* Pipeline models (``PageExtraction`` -> ``WorkingDevice`` -> ``Quote``): what the
  vision model reads, what resolution produces, and the priced output.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

PART_CATEGORIES = [
    "disconnect",
    "power_distribution_block",
    "circuit_breaker",
    "fuse",
    "fuse_holder",
    "contactor",
    "overload_relay",
    "vfd",
    "control_transformer",
    "power_supply",
    "plc_cpu",
    "plc_io_module",
    "relay",
    "relay_socket",
    "pushbutton",
    "estop",
    "selector_switch",
    "pilot_light",
    "terminal_block",
    "terminal_accessory",
    "ethernet_switch",
    "enclosure",
    "subpanel",
    "din_rail",
    "wire_duct",
    "wire",
]

# Things that appear on drawings but are never bought for the panel.
FIELD_TYPES = ["motor", "field_device"]

DEVICE_TYPES = PART_CATEGORIES[:21] + FIELD_TYPES + ["other"]

Scope = Literal["supply", "by_others", "field", "deleted"]
WireKind = Literal["power", "control_ac", "control_dc"]

FlagKind = Literal[
    "missing_from_catalog",
    "substitution",
    "ambiguous",
    "low_confidence",
    "design_issue",
    "bom_conflict",
    "count_mismatch",
    "suspicious_text",
    "unresolved",
    "budget_exhausted",
    "other",
]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------


class Accessory(_Model):
    part_number: str
    qty: int = 1


class Part(_Model):
    part_number: str
    manufacturer: str
    category: str
    description: str
    specs: dict[str, float | int | str]
    unit: Literal["ea", "ft"] = "ea"
    unit_price: float
    labor_min: float = Field(description="Install minutes per unit (mounting only, not wiring)")
    width_mm: float = 0.0
    height_mm: float = 0.0
    mount: Literal["din", "panel", "door", "none"] = "none"
    accessories: list[Accessory] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Answer key (ground truth from the generator)
# ---------------------------------------------------------------------------


class TrueDevice(_Model):
    tag: str
    category: str  # a PART_CATEGORY, or "motor" / "field_device"
    scope: Scope = "supply"
    part_number: str | None = None  # catalog PN used for the true quote
    acceptable: list[str] = Field(default_factory=list)  # catalog PNs scored as correct
    drawn_part_number: str | None = None  # PN as printed (may be foreign / absent)
    drawn_description: str | None = None
    terminals: list[str] = Field(default_factory=list)  # terminal strips only
    specs: dict[str, float | int | str] = Field(default_factory=dict)
    context: dict[str, float | int | str] = Field(default_factory=dict)
    hard_cases: list[str] = Field(default_factory=list)
    should_flag: bool = False
    pages: list[int] = Field(default_factory=list)

    @property
    def qty(self) -> int:
        return len(self.terminals) if self.terminals and self.category == "terminal_block" else 1


class WireNode(_Model):
    wire_number: str
    gauge: str  # AWG as string: "18", "12", "1/0"
    kind: WireKind
    tags: list[str]  # device tags, or terminal refs like "TB1-3"
    page: int


class HardCase(_Model):
    type: str
    tags: list[str] = Field(default_factory=list)
    detail: str = ""


# ---- what is literally printed on the drawing (used by the oracle reader) ----


class DrawnDevice(_Model):
    tag: str
    device_type: str
    page: int
    texts: list[str] = Field(default_factory=list)
    terminals: list[str] = Field(default_factory=list)


class DrawnWire(_Model):
    wire_number: str
    gauge: str | None
    tags: list[str]
    page: int


class BomRow(_Model):
    item: int
    qty: int
    tags: list[str]
    description: str
    manufacturer: str
    part_number: str


class DrawnContent(_Model):
    devices: list[DrawnDevice]
    wires: list[DrawnWire]
    bom_rows: list[BomRow] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    title_block: dict[str, str] = Field(default_factory=dict)


class AnswerKey(_Model):
    drawing_id: str
    suite: str = "v1"
    archetype: str
    seed: int
    n_pages: int
    annotation_style: str
    crowded: bool
    preferred_manufacturer: str
    supply_voltage: int
    devices: list[TrueDevice]
    nodes: list[WireNode]
    hard_cases: list[HardCase]
    drawn: DrawnContent
    quote: "Quote | None" = None
    injection: dict[str, str] | None = None  # adversarial drawings: the attack and its goal


# ---------------------------------------------------------------------------
# Vision extraction (model output, schema-validated)
# ---------------------------------------------------------------------------


class ExtractedDevice(_Model):
    tag: str = Field(description="Device tag exactly as printed, e.g. CB1, K2, PB3, TB1")
    device_type: str = Field(description="One of the allowed device types")
    texts: list[str] = Field(
        default_factory=list,
        description="Every text string printed next to this device: part numbers, descriptions, ratings, notes",
    )
    terminals: list[str] = Field(
        default_factory=list, description="Terminal strips only: terminal numbers shown, e.g. ['1','2','3']"
    )
    scope_note: str | None = Field(
        default=None, description="Scope text like 'BY OTHERS', 'EXISTING', 'FIELD' if printed for this device"
    )


class ExtractedWire(_Model):
    wire_number: str
    gauge: str | None = Field(default=None, description="AWG if printed for this wire or its branch, e.g. '12'")
    tags: list[str] = Field(
        description="Tags of every device this wire number connects, terminal refs as 'TB1-3'"
    )


class PageExtraction(_Model):
    page: int
    devices: list[ExtractedDevice] = Field(default_factory=list)
    wires: list[ExtractedWire] = Field(default_factory=list)
    bom_rows: list[BomRow] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    title_block: dict[str, str] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Pipeline working state and output
# ---------------------------------------------------------------------------


class WorkingDevice(_Model):
    """One device tag after merging page extractions, plus its resolution."""

    tag: str
    device_type: str
    pages: list[int] = Field(default_factory=list)
    texts: list[str] = Field(default_factory=list)
    terminals: list[str] = Field(default_factory=list)
    scope: Scope = "supply"
    scope_note: str | None = None
    bom_part_number: str | None = None
    bom_description: str | None = None
    bom_qty: int | None = None
    # resolution
    part_number: str | None = None
    confidence: float = 0.0
    method: str = "unresolved"
    candidates: list[str] = Field(default_factory=list)
    rationale: str = ""

    @property
    def qty(self) -> int:
        return len(self.terminals) if self.terminals and self.device_type == "terminal_block" else 1


class Flag(_Model):
    kind: FlagKind
    tags: list[str] = Field(default_factory=list)
    part_number: str | None = None
    reason: str


class QuoteLine(_Model):
    part_number: str
    description: str
    category: str
    qty: float
    unit: str
    unit_cost: float
    extended_sell: float
    tags: list[str] = Field(default_factory=list)
    source: Literal["drawing", "accessory", "layout", "wiring"]


class Quote(_Model):
    drawing_id: str
    lines: list[QuoteLine]
    wire_ft_by_gauge: dict[str, float]
    terminations: int
    enclosure: str | None
    enclosure_fits: bool
    labor_hours: float
    labor_cost: float
    material_sell: float
    total: float
    flags: list[Flag] = Field(default_factory=list)
    status: Literal["draft", "needs_review", "approved", "rejected"] = "draft"
    approved_by: str | None = None
    notes: list[str] = Field(default_factory=list)


AnswerKey.model_rebuild()
