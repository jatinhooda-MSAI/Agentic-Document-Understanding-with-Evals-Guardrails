"""Generate drawing datasets: PDF + answer key + layout, one folder per drawing.

    python -m bomagent.generator.dataset            # dev, test, adversarial splits
    python -m bomagent.generator.dataset --split dev --n 3
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..catalog.catalog import load_catalog
from ..config import SYNTHETIC_DIR
from ..rules.quote import QuoteDevice, build_quote
from ..rules.wiring import NodeIn
from ..schemas import AnswerKey
from .render import render_panel
from .spec import ARCHETYPES, INJECTIONS, PanelBuilder

SPLITS = {
    "dev": {"n": 10, "seed0": 1000, "injection": False},
    "test": {"n": 30, "seed0": 2000, "injection": False},
    "adversarial": {"n": 10, "seed0": 3000, "injection": True},
}
# v1: the original suite (frozen). v2: generator fixes + harder traps, new seeds.
SUITES = {"v1": {"level": 1, "seed_offset": 0}, "v2": {"level": 2, "seed_offset": 20000}}


def true_quote(key: AnswerKey):
    catalog = load_catalog()
    devices = [QuoteDevice(d.tag, d.category, d.part_number, d.scope, list(d.terminals)) for d in key.devices]
    nodes = [NodeIn(n.wire_number, n.gauge, list(n.tags)) for n in key.nodes]
    quote, layout, wires = build_quote(key.drawing_id, devices, nodes, catalog)
    return quote


def generate_one(drawing_id: str, seed: int, out_dir: Path, archetype: str | None = None,
                 injection: str | None = None, **kw) -> AnswerKey:
    catalog = load_catalog()
    b = PanelBuilder(drawing_id, seed, catalog, archetype=archetype, injection=injection, **kw)
    panel = b.build()
    bom = b.bom_rows() if panel.bom else []
    out_dir.mkdir(parents=True, exist_ok=True)
    page_texts, layout = render_panel(panel, bom, out_dir / "drawing.pdf")
    drawn = b.drawn_content(panel, bom, page_texts)
    key = b.answer_key(panel, bom, drawn)
    key.quote = true_quote(key)
    (out_dir / "answer_key.json").write_text(key.model_dump_json(indent=1))
    (out_dir / "layout.json").write_text(json.dumps(layout))
    return key


def generate_split(split: str, n: int | None = None, suite: str = "v2", root: Path = SYNTHETIC_DIR) -> list[AnswerKey]:
    cfg = SPLITS[split]
    sc = SUITES[suite]
    n = n or cfg["n"]
    keys = []
    for i in range(n):
        seed = cfg["seed0"] + sc["seed_offset"] + i
        did = f"{split[:3]}-{i:03d}"
        inj = INJECTIONS[i % len(INJECTIONS)][0] if cfg["injection"] else None
        key = generate_one(did, seed, root / suite / split / did, archetype=ARCHETYPES[i % len(ARCHETYPES)],
                           injection=inj, level=sc["level"])
        keys.append(key)
        hc = ",".join(sorted({h.type for h in key.hard_cases})) or "-"
        n_supply = sum(1 for d in key.devices if d.scope == "supply")
        print(f"{did}  {key.archetype:14s} style={key.annotation_style:5s} pages={key.n_pages} "
              f"devices={n_supply:3d} total=${key.quote.total:>9,.2f}  [{hc}]")
    return keys


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=list(SPLITS), action="append")
    ap.add_argument("--n", type=int)
    ap.add_argument("--suite", choices=list(SUITES), default="v2")
    args = ap.parse_args(argv)
    for split in args.split or list(SPLITS):
        print(f"== {args.suite} {split}")
        generate_split(split, args.n, args.suite)


if __name__ == "__main__":
    main()
