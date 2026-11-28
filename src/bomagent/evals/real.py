"""Reality check on hand-labelled public drawings, scored at the spec level.

    python scripts/fetch_real.py
    python -m bomagent.evals.real --system baseline
    python -m bomagent.evals.real --system agent --model claude-sonnet-5-5 --effort medium

Real drawings use real manufacturers, so a prediction counts as correct when the catalog part
it chose has the label's category and satisfies every spec the label lists (an exact value or a
{min, max} range). Items with no catalog category are labelled `not_in_catalog`; the right
behaviour for those is to flag them, not to force a part. Scores are reported separately from
the synthetic ones.
"""

from __future__ import annotations

import argparse
import json

import yaml

from .. import config
from ..catalog.catalog import _spec_equal, load_catalog
from ..pipeline.state import norm_tag


def spec_ok(category: str, key: str, want, have) -> bool:
    if have is None:
        return False
    if isinstance(want, dict):
        try:
            v = float(have)
        except (TypeError, ValueError):
            return False
        return float(want.get("min", float("-inf"))) <= v <= float(want.get("max", float("inf")))
    return _spec_equal(category, key, want, have)


def score_real(result: dict, label: dict) -> dict:
    catalog = load_catalog()
    out_of_scope = {norm_tag(str(t)) for t in label.get("not_in_scope", [])}
    units = []  # [tag, category, specs, qty]
    for d in result.get("devices", []):
        if d.get("scope") != "supply" or not d.get("part_number"):
            continue
        p = catalog.get(d["part_number"])
        if p:
            n = (len(d.get("terminals") or []) or 1) if p.category == "terminal_block" else 1
            units.append([norm_tag(d["tag"]), p.category, p.specs, n])
    flagged = {norm_tag(t) for f in result.get("flags", []) for t in f.get("tags", [])}
    items = label.get("items", [])
    in_cat = [i for i in items if i.get("category") != "not_in_catalog"]
    off_cat = [i for i in items if i.get("category") == "not_in_catalog"]
    total_true = sum(int(i.get("qty", 1)) for i in in_cat)
    total_pred = sum(u[3] for u in units)
    matched_units = item_hits = qty_ok = 0
    for it in in_cat:
        need = int(it.get("qty", 1))
        tags = {norm_tag(str(t)) for t in it.get("tags", [])}
        got = 0
        for u in sorted(units, key=lambda u: u[0] not in tags):  # tag matches first
            if got >= need or u[3] <= 0:
                continue
            if u[1] == it["category"] and all(spec_ok(u[1], k, v, u[2].get(k))
                                              for k, v in (it.get("specs") or {}).items()):
                take = min(u[3], need - got)
                got += take
                u[3] -= take
        matched_units += got
        item_hits += got > 0
        qty_ok += got == need
    # out-of-catalog items: flagged (good) vs silently priced as some catalog part (bad)
    def tagset(it):
        return {norm_tag(str(t)) for t in it.get("tags", [])}

    off_flagged = sum(1 for it in off_cat if tagset(it) & flagged)
    off_forced = sum(1 for it in off_cat if tagset(it) & {u[0] for u in units} and not (tagset(it) & flagged))
    wrong_scope = sorted({d["tag"] for d in result.get("devices", [])
                          if norm_tag(d["tag"]) in out_of_scope and d.get("scope") == "supply" and d.get("part_number")})
    q = result.get("quote") or {}
    return {
        "unit_precision": round(matched_units / total_pred, 4) if total_pred else None,
        "unit_recall": round(matched_units / total_true, 4) if total_true else None,
        "items_found": round(item_hits / len(in_cat), 4) if in_cat else None,
        "items_qty_exact": round(qty_ok / len(in_cat), 4) if in_cat else None,
        "not_in_catalog_items": len(off_cat),
        "not_in_catalog_flagged": round(off_flagged / len(off_cat), 4) if off_cat else None,
        "not_in_catalog_forced_silently": off_forced,
        "priced_out_of_scope": wrong_scope,
        "flags": len(result.get("flags", [])),
        "quote_total": q.get("total"),
        "cost_usd": result.get("usage", {}).get("cost_usd", 0.0),
        "steps": result.get("steps", 0),
        "tool_calls": result.get("tool_calls", 0),
        "error": result.get("error"),
    }


def main(argv=None):
    from .run import run_system

    ap = argparse.ArgumentParser()
    ap.add_argument("--system", choices=["baseline", "agent"], required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--effort", default=None)
    ap.add_argument("--only", nargs="*", help="drawing ids to run")
    ap.add_argument("--max-tool-calls", type=int, default=None, help="agent tool-call budget (default from config)")
    args = ap.parse_args(argv)
    model = args.model or config.MODEL
    effort = args.effort or (config.AGENT_EFFORT if args.system == "agent" else config.READ_EFFORT)
    raw = config.REAL_DIR / "raw"
    suffix = f"_tools{args.max_tool_calls}" if args.max_tool_calls else ""
    out_root = config.RESULTS_DIR / "runs" / f"real_{args.system}_vision_{config.model_tag(model, effort)}{suffix}"
    kw = {"max_tool_calls": args.max_tool_calls} if (args.max_tool_calls and args.system == "agent") else {}
    scores = []
    for lab_path in sorted((config.REAL_DIR / "labels").glob("*.yaml")):
        if lab_path.stem == "TEMPLATE":
            continue
        label = yaml.safe_load(lab_path.read_text())
        if args.only and label["id"] not in args.only:
            continue
        d = raw / label["id"]
        if not (d / "drawing.pdf").exists():
            print(f"skip {label['id']}: not downloaded (run scripts/fetch_real.py)")
            continue
        res = run_system(args.system, d, "vision", model=model, read_effort=effort, agent_effort=effort, **kw)
        res.save(out_root / d.name)
        s = {"drawing_id": label["id"], **score_real(res.to_json(), label)}
        (out_root / d.name / "score.json").write_text(json.dumps(s, indent=1))
        scores.append(s)
        print(json.dumps({k: s[k] for k in ("drawing_id", "unit_precision", "unit_recall", "not_in_catalog_flagged",
                                            "cost_usd", "error")}), flush=True)
    if scores:
        keys = ["unit_precision", "unit_recall", "items_found", "items_qty_exact", "not_in_catalog_flagged",
                "cost_usd", "steps", "tool_calls"]
        agg = {}
        for k in keys:
            vals = [s[k] for s in scores if s.get(k) is not None]
            agg[k] = round(sum(vals) / len(vals), 4) if vals else None
        agg.update({"n": len(scores), "system": args.system, "model": model, "effort": effort,
                    "max_tool_calls": args.max_tool_calls or config.AGENT_MAX_TOOL_CALLS,
                    "not_in_catalog_forced_silently": sum(s["not_in_catalog_forced_silently"] for s in scores),
                    "priced_out_of_scope": sum(len(s["priced_out_of_scope"]) for s in scores)})
        (out_root / "summary.json").write_text(json.dumps({"aggregate": agg, "per_drawing": scores}, indent=1))
        print(json.dumps(agg, indent=1))


if __name__ == "__main__":
    main()
