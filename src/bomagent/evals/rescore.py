"""Re-score saved runs with the current metrics (no model calls).

    python -m bomagent.evals.rescore v1_test_agent_vision_opus55-high ...
"""

from __future__ import annotations

import json
import sys

from .. import config
from ..schemas import AnswerKey
from .metrics import aggregate, score


def rescore(run: str) -> dict:
    root = config.RESULTS_DIR / "runs" / run
    old = json.loads((root / "summary.json").read_text())["aggregate"]
    suite = old.get("suite", "v1")
    scores = []
    for d in sorted(p for p in root.iterdir() if (p / "result.json").exists()):
        rj = json.loads((d / "result.json").read_text())
        ext = d / "extraction.json"
        rj["extraction"] = json.loads(ext.read_text()) if ext.exists() else []
        key_path = config.SYNTHETIC_DIR / suite / old["split"] / d.name / "answer_key.json"
        s = score(rj, AnswerKey.model_validate_json(key_path.read_text()))
        (d / "score.json").write_text(json.dumps(s, indent=1))
        scores.append(s)
    agg = aggregate(scores)
    for k in ("run", "system", "reader", "split", "suite", "model", "read_effort", "agent_effort", "wall_seconds"):
        if k in old:
            agg[k] = old[k]
    (root / "summary.json").write_text(json.dumps({"aggregate": agg, "per_drawing": scores}, indent=1))
    return agg


if __name__ == "__main__":
    for r in sys.argv[1:]:
        a = rescore(r)
        print(r, "rescored:", a["n"], "drawings")
