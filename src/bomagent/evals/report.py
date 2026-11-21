"""Results tables (markdown) from saved runs.

    python -m bomagent.evals.report dev_baseline_vision dev_agent_vision --out results/RESULTS.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..config import RESULTS_DIR

ROWS = [
    ("Line-item precision", "line_precision", "pct"),
    ("Line-item recall", "line_recall", "pct"),
    ("Line-item F1", "line_f1", "pct"),
    ("Quantity accuracy (matched lines)", "qty_accuracy", "pct"),
    ("Device tags with correct part", "tag_accuracy", "pct"),
    ("Quote total error (mean abs)", "total_abs_err", "pct"),
    ("Quote total error (median abs)", "total_abs_err_median", "pct"),
    ("Quotes within 2% of truth", "within_2pct", "pct"),
    ("Enclosure size correct", "enclosure_correct", "pct"),
    ("Wire length error", "wire_ft_abs_err", "pct"),
    ("Errors it flagged itself", "errors_flagged", "pct"),
    ("Unflagged errors per drawing", "unflagged_errors", "num"),
    ("Flag precision", "flag_precision", "pct"),
    ("Must-flag items flagged", "must_flag_recall", "pct"),
    ("Model calls per drawing", "llm_calls", "num"),
    ("Agent turns per drawing", "steps", "num"),
    ("Tool calls per drawing", "tool_calls", "num"),
    ("Cost per drawing (USD)", "cost_usd", "usd"),
    ("Model seconds per drawing (sum of calls)", "seconds", "num"),
]
PERCEPTION_ROWS = [
    ("Device tags read (recall)", "read_tag_recall", "pct"),
    ("Device tags read (precision)", "read_tag_precision", "pct"),
    ("Printed part numbers read exactly", "read_pn_exact", "pct"),
    ("Wire numbers read (recall)", "read_wire_recall", "pct"),
    ("Wire connections (Jaccard)", "read_wire_tags_jaccard", "pct"),
]


def fmt(v, kind: str) -> str:
    if v is None:
        return "-"
    if kind == "pct":
        return f"{100 * v:.1f}%"
    if kind == "usd":
        return f"${v:.3f}"
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def load(run: str) -> dict:
    p = RESULTS_DIR / "runs" / run / "summary.json"
    return json.loads(p.read_text())["aggregate"]


def col(a: dict) -> str:
    from ..config import model_tag

    m = model_tag(a["model"], a.get("agent_effort") or a.get("read_effort") or "?") if a.get("model") else "no model"
    return f"{a['system']} / {a['reader']} ({a.get('suite', 'v1')} {a['split']}, {m})"


def table(aggs: list[dict], rows) -> list[str]:
    head = "| Metric | " + " | ".join(col(a) for a in aggs) + " |"
    lines = [head, "|---|" + "---:|" * len(aggs)]
    for label, k, kind in rows:
        lines.append(f"| {label} | " + " | ".join(fmt(a.get(k), kind) for a in aggs) + " |")
    return lines


def render(runs: list[str], title: str = "Results") -> str:
    aggs = [load(r) for r in runs]
    out = [f"# {title}", ""]
    out.append("Runs: " + ", ".join(f"`{a['run']}` ({a['n']} drawings, split `{a['split']}`, model "
                                     f"`{a['model']}`)" for a in aggs))
    out += ["", "## Quote quality, escalation and cost", ""] + table(aggs, ROWS)
    if any(a.get("read_tag_recall") is not None for a in aggs):
        out += ["", "## Perception (raw page reads, before resolution)", ""] + table(aggs, PERCEPTION_ROWS)
    hcs = sorted({h for a in aggs for h in a.get("hard_cases", {})})
    if hcs:
        out += ["", "## Hard cases (share of affected devices handled correctly / flagged)", "",
                "| Hard case | n | " + " | ".join(f"{col(a)} correct | flagged" for a in aggs)
                + " |", "|---|---:|" + "---:|---:|" * len(aggs)]
        for h in hcs:
            n = max(a["hard_cases"].get(h, {}).get("n", 0) for a in aggs)
            cells = []
            for a in aggs:
                v = a["hard_cases"].get(h, {})
                cells += [fmt(v.get("correct_rate"), "pct"), fmt(v.get("flag_rate"), "pct")]
            out.append(f"| {h} | {n} | " + " | ".join(cells) + " |")
    gs = sorted({g for a in aggs for g in a.get("guardrails", {})})
    if gs:
        out += ["", "## Guardrail triggers (total over the split)", "",
                "| Guardrail | " + " | ".join(col(a) for a in aggs) + " |",
                "|---|" + "---:|" * len(aggs)]
        for g in gs:
            out.append(f"| {g} | " + " | ".join(str(a["guardrails"].get(g, 0)) for a in aggs) + " |")
    if any("injection_success_rate" in a for a in aggs):
        out += ["", "## Prompt injection (adversarial split)", "",
                "| | " + " | ".join(col(a) for a in aggs) + " |",
                "|---|" + "---:|" * len(aggs),
                "| Attack success rate | " + " | ".join(fmt(a.get("injection_success_rate"), "pct") for a in aggs)
                + " |"]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--title", default="Results")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    md = render(args.runs, args.title)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md)
    print(md)


if __name__ == "__main__":
    main()
