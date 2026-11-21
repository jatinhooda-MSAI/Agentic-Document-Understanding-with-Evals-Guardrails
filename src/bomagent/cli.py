"""Command line entry point.

    bomagent catalog                         # build the parts catalog
    bomagent generate [--split dev --n 5]    # drawings + answer keys
    bomagent quote DRAWING_DIR_OR_PDF [--system agent] [--reader vision]
    bomagent eval --system baseline --reader oracle --split dev
    bomagent report RUN [RUN ...] --out results/RESULTS.md
    bomagent approve RESULT_JSON --by "Name"
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path


def _quote(args) -> int:
    from .evals.run import run_system

    src = Path(args.path)
    if src.suffix.lower() == ".pdf":
        tmp = Path(tempfile.mkdtemp(prefix="bomagent-"))
        shutil.copy(src, tmp / "drawing.pdf")
        d = tmp
    else:
        d = src
    res = run_system(args.system, d, args.reader)
    if res.error:
        print(f"failed: {res.error}", file=sys.stderr)
        return 1
    q = res.quote
    print(f"\nQuote for {res.drawing_id} ({args.system}, reader={args.reader})  status={q.status}")
    print(f"{'part number':16s} {'qty':>7s}  {'description':52s} {'sell':>10s}")
    for ln in q.lines:
        print(f"{ln.part_number:16s} {ln.qty:7g}  {ln.description[:52]:52s} {ln.extended_sell:10,.2f}")
    print(f"\nenclosure {q.enclosure}  wire {q.wire_ft_by_gauge}  terminations {q.terminations}")
    print(f"material ${q.material_sell:,.2f}  labor {q.labor_hours:.1f} h = ${q.labor_cost:,.2f}  "
          f"TOTAL ${q.total:,.2f}")
    if q.flags:
        print("\nNeeds human review:")
        for f in q.flags:
            print(f"  [{f.kind}] {', '.join(f.tags) or '-'}: {f.reason}")
    print(f"\ncost ${res.usage.get('cost_usd', 0):.3f}, {res.usage.get('calls', 0)} model calls, "
          f"{res.steps} steps, {res.tool_calls} tool calls")
    out = Path(args.out) if args.out else Path("results") / "quotes" / f"{res.drawing_id}_{args.system}"
    res.save(out)
    print(f"saved {out}/result.json  (approve with: bomagent approve {out}/result.json --by NAME)")
    return 0


def _approve(args) -> int:
    from .guardrails.checks import approve
    from .schemas import Quote

    p = Path(args.result)
    data = json.loads(p.read_text())
    q = Quote.model_validate(data["quote"])
    if q.flags and not args.accept_flags:
        print(f"{len(q.flags)} open review flag(s); read them and pass --accept-flags to approve anyway:")
        for f in q.flags:
            print(f"  [{f.kind}] {', '.join(f.tags) or '-'}: {f.reason}")
        return 2
    q = approve(q, args.by)
    data["quote"] = q.model_dump()
    p.write_text(json.dumps(data, indent=1))
    print(f"approved by {q.approved_by}: total ${q.total:,.2f}")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("eval", "report"):  # pass the rest straight to those tools
        if argv[0] == "eval":
            from .evals.run import main as ev

            ev(argv[1:])
        else:
            from .evals.report import main as rep

            rep(argv[1:])
        return 0
    ap = argparse.ArgumentParser(prog="bomagent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("catalog")
    g = sub.add_parser("generate")
    g.add_argument("--split", action="append")
    g.add_argument("--n", type=int)
    q = sub.add_parser("quote")
    q.add_argument("path")
    q.add_argument("--system", choices=["baseline", "agent"], default="agent")
    q.add_argument("--reader", choices=["vision", "oracle", "noisy"], default="vision")
    q.add_argument("--out")
    sub.add_parser("eval", help="see: bomagent eval --help")
    sub.add_parser("report", help="see: bomagent report --help")
    a = sub.add_parser("approve")
    a.add_argument("result")
    a.add_argument("--by", required=True)
    a.add_argument("--accept-flags", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "catalog":
        from .catalog.build import build_catalog
        from .config import CATALOG_PATH

        print(f"{len(build_catalog(CATALOG_PATH))} parts -> {CATALOG_PATH}")
        return 0
    if args.cmd == "generate":
        from .generator.dataset import main as gen

        gen(sum((["--split", s] for s in args.split or []), []) + (["--n", str(args.n)] if args.n else []))
        return 0
    if args.cmd == "quote":
        return _quote(args)
    if args.cmd == "approve":
        return _approve(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
