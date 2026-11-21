"""Eval runner: run a system over a split, save every result, score, aggregate.

    python -m bomagent.evals.run --system baseline --reader oracle --split dev
    python -m bomagent.evals.run --system agent --split test --suite v2 --model claude-sonnet-5-5 --effort medium
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import config
from ..pipeline.baseline import load_key, run_baseline
from ..vision.llm import LLM
from .metrics import aggregate, score


def run_system(system: str, drawing_dir: Path, reader: str, model: str | None = None,
               read_effort: str | None = None, agent_effort: str | None = None, **kw):
    llm = LLM(model=model or config.MODEL)
    if system == "baseline":
        return run_baseline(drawing_dir, reader, llm=llm, read_effort=read_effort or config.READ_EFFORT)
    if system == "agent":
        from ..agent.loop import run_agent

        return run_agent(drawing_dir, reader, llm=llm, effort=agent_effort or config.AGENT_EFFORT,
                         read_effort=read_effort or config.READ_EFFORT, **kw)
    raise ValueError(system)


def run_name_for(suite: str, split: str, system: str, reader: str, model: str, effort: str) -> str:
    uses_model = reader == "vision" or system == "agent"
    tag = config.model_tag(model, effort) if uses_model else "nomodel"
    return f"{suite}_{split}_{system}_{reader}_{tag}"


def run_split(system: str, reader: str, split: str, limit: int | None = None, workers: int = 1,
              run_name: str | None = None, suite: str | None = None, model: str | None = None,
              effort: str | None = None, **kw) -> dict:
    suite = suite or config.SUITE
    model = model or config.MODEL
    read_effort = effort or config.READ_EFFORT
    agent_effort = effort or config.AGENT_EFFORT
    root = config.SYNTHETIC_DIR / suite
    drawings = sorted(p for p in (root / split).iterdir() if (p / "drawing.pdf").exists())
    if limit:
        drawings = drawings[:limit]
    run_name = run_name or run_name_for(suite, split, system, reader, model, agent_effort)
    out_root = config.RESULTS_DIR / "runs" / run_name
    out_root.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    def one(d: Path) -> dict:
        res = run_system(system, d, reader, model=model, read_effort=read_effort, agent_effort=agent_effort, **kw)
        res.save(out_root / d.name)
        rj = res.to_json()
        rj["extraction"] = res.extraction
        key = load_key(d)
        s = score(rj, key) if key else {"drawing_id": d.name, "error": "no answer key"}
        (out_root / d.name / "score.json").write_text(json.dumps(s, indent=1))
        flag = " ERROR " + str(res.error) if res.error else ""
        print(f"  {d.name}: total_err={s.get('total_abs_err', 1):.1%} F1={s.get('line_f1') or 0:.2f} "
              f"flagged_errors={s.get('errors_flagged')} cost=${s.get('cost_usd', 0):.3f}{flag}", flush=True)
        return s

    with ThreadPoolExecutor(max_workers=workers) as ex:
        scores = list(ex.map(one, drawings))
    agg = aggregate(scores)
    uses_model = reader == "vision" or system == "agent"
    agg.update({"run": run_name, "system": system, "reader": reader, "split": split, "suite": suite,
                "model": model if uses_model else None,
                "read_effort": read_effort if reader == "vision" else None,
                "agent_effort": agent_effort if system == "agent" else None,
                "wall_seconds": round(time.time() - t0, 1)})
    (out_root / "summary.json").write_text(json.dumps({"aggregate": agg, "per_drawing": scores}, indent=1))
    return agg


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", choices=["baseline", "agent"], required=True)
    ap.add_argument("--reader", choices=["vision", "oracle", "noisy"], default="vision")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--suite", default=None, help="synthetic dataset version (v1, v2); default from config")
    ap.add_argument("--model", default=None)
    ap.add_argument("--effort", default=None, help="effort for page reads and agent turns")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--name")
    args = ap.parse_args(argv)
    agg = run_split(args.system, args.reader, args.split, args.limit, args.workers, args.name, args.suite,
                    args.model, args.effort)
    keys = ["line_f1", "qty_accuracy", "tag_accuracy", "total_abs_err", "errors_flagged", "unflagged_errors",
            "must_flag_recall", "cost_usd", "steps"]
    print(json.dumps({k: agg.get(k) for k in keys}, indent=1))


if __name__ == "__main__":
    main()
