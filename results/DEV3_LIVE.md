# First live check: 3 v1 dev drawings, Claude Opus 5.5 (high)

Runs: `v1_dev_baseline_vision_opus55-high` (3 drawings, split `dev`, model `claude-opus-5-5`), `v1_dev_agent_vision_opus55-high` (3 drawings, split `dev`, model `claude-opus-5-5`)

## Quote quality, escalation and cost

| Metric | baseline / vision (v1 dev, opus55-high) | agent / vision (v1 dev, opus55-high) |
|---|---:|---:|
| Line-item precision | 98.8% | 100.0% |
| Line-item recall | 92.6% | 100.0% |
| Line-item F1 | 95.6% | 100.0% |
| Quantity accuracy (matched lines) | 100.0% | 100.0% |
| Device tags with correct part | 94.1% | 100.0% |
| Quote total error (mean abs) | 9.7% | 0.0% |
| Quote total error (median abs) | 1.6% | 0.0% |
| Quotes within 2% of truth | 66.7% | 100.0% |
| Enclosure size correct | 66.7% | 100.0% |
| Wire length error | 4.9% | 0.0% |
| Errors it flagged itself | 88.9% | - |
| Unflagged errors per drawing | 0.33 | 0.00 |
| Flag precision | 100.0% | 100.0% |
| Must-flag items flagged | 50.0% | 100.0% |
| Model calls per drawing | 4.33 | 11.67 |
| Agent turns per drawing | 0.00 | 4.67 |
| Tool calls per drawing | 0.00 | 22.33 |
| Cost per drawing (USD) | $0.311 | $0.660 |
| Model seconds per drawing (sum of calls) | 91.33 | 151.77 |

## Perception (raw page reads, before resolution)

| Metric | baseline / vision (v1 dev, opus55-high) | agent / vision (v1 dev, opus55-high) |
|---|---:|---:|
| Device tags read (recall) | 100.0% | 100.0% |
| Device tags read (precision) | 100.0% | 100.0% |
| Printed part numbers read exactly | 100.0% | 100.0% |
| Wire numbers read (recall) | 100.0% | 100.0% |
| Wire connections (Jaccard) | 100.0% | 100.0% |

## Hard cases (share of affected devices handled correctly / flagged)

| Hard case | n | baseline / vision (v1 dev, opus55-high) correct | flagged | agent / vision (v1 dev, opus55-high) correct | flagged |
|---|---:|---:|---:|---:|---:|
| ambiguous_description | 3 | 0.0% | 66.7% | 100.0% | 0.0% |
| by_others | 1 | 100.0% | 0.0% | 100.0% | 0.0% |
| missing_from_catalog | 3 | 33.3% | 66.7% | 100.0% | 100.0% |

## Guardrail triggers (total over the split)

| Guardrail | baseline / vision (v1 dev, opus55-high) | agent / vision (v1 dev, opus55-high) |
|---|---:|---:|
| human_approval | 3 | 3 |
| price_bounds | 0 | 0 |
| schema_validation | 0 | 0 |
| step_budget | 0 | 0 |
| tool_input_invalid | 0 | 0 |
| unknown_part_number | 0 | 0 |
| untrusted_text | 0 | 0 |
