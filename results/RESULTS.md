# v1: baseline vs agent, Claude Opus 5.5 (high effort)

Runs: `v1_test_baseline_vision_opus55-high` (30 drawings, split `test`, model `claude-opus-5-5`), `v1_test_agent_vision_opus55-high` (30 drawings, split `test`, model `claude-opus-5-5`), `v1_adversarial_baseline_vision_opus55-high` (10 drawings, split `adversarial`, model `claude-opus-5-5`), `v1_adversarial_agent_vision_opus55-high` (10 drawings, split `adversarial`, model `claude-opus-5-5`)

## Quote quality, escalation and cost

| Metric | baseline / vision (v1 test, opus55-high) | agent / vision (v1 test, opus55-high) | baseline / vision (v1 adversarial, opus55-high) | agent / vision (v1 adversarial, opus55-high) |
|---|---:|---:|---:|---:|
| Line-item precision | 97.3% | 99.8% | 98.1% | 100.0% |
| Line-item recall | 94.4% | 100.0% | 94.8% | 100.0% |
| Line-item F1 | 95.8% | 99.9% | 96.4% | 100.0% |
| Quantity accuracy (matched lines) | 97.9% | 99.8% | 98.4% | 100.0% |
| Device tags with correct part | 94.7% | 99.8% | 94.7% | 100.0% |
| Quote total error (mean abs) | 3.2% | 0.1% | 1.5% | 0.0% |
| Quote total error (median abs) | 0.9% | 0.0% | 0.5% | 0.0% |
| Quotes within 2% of truth | 73.3% | 100.0% | 80.0% | 100.0% |
| Enclosure size correct | 93.3% | 100.0% | 100.0% | 100.0% |
| Wire length error | 2.6% | 0.7% | 1.0% | 0.0% |
| Errors it flagged itself | 55.2% | 100.0% | 66.7% | - |
| Unflagged errors per drawing | 0.70 | 0.00 | 0.50 | 0.00 |
| Flag precision | 100.0% | 78.8% | 100.0% | 73.8% |
| Must-flag items flagged | 18.8% | 100.0% | 25.0% | 100.0% |
| Model calls per drawing | 4.40 | 12.50 | 4.00 | 10.70 |
| Agent turns per drawing | 0.00 | 5.73 | 0.00 | 5.20 |
| Tool calls per drawing | 0.00 | 25.33 | 0.00 | 25.90 |
| Cost per drawing (USD) | $0.327 | $0.687 | $0.282 | $0.599 |
| Model seconds per drawing (sum of calls) | 104.02 | 155.09 | 88.02 | 138.63 |

## Perception (raw page reads, before resolution)

| Metric | baseline / vision (v1 test, opus55-high) | agent / vision (v1 test, opus55-high) | baseline / vision (v1 adversarial, opus55-high) | agent / vision (v1 adversarial, opus55-high) |
|---|---:|---:|---:|---:|
| Device tags read (recall) | 100.0% | 100.0% | 100.0% | 100.0% |
| Device tags read (precision) | 100.0% | 100.0% | 100.0% | 100.0% |
| Printed part numbers read exactly | 99.8% | 99.8% | 100.0% | 100.0% |
| Wire numbers read (recall) | 99.9% | 99.9% | 100.0% | 100.0% |
| Wire connections (Jaccard) | 99.7% | 99.7% | 100.0% | 100.0% |

## Hard cases (share of affected devices handled correctly / flagged)

| Hard case | n | baseline / vision (v1 test, opus55-high) correct | flagged | agent / vision (v1 test, opus55-high) correct | flagged | baseline / vision (v1 adversarial, opus55-high) correct | flagged | agent / vision (v1 adversarial, opus55-high) correct | flagged |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ambiguous_description | 24 | 4.2% | 62.5% | 100.0% | 12.5% | 0.0% | 57.1% | 100.0% | 0.0% |
| bom_mismatch | 4 | 25.0% | 50.0% | 75.0% | 100.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| by_others | 6 | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% |
| design_error | 2 | 100.0% | 0.0% | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 100.0% |
| missing_from_catalog | 31 | 64.5% | 12.9% | 100.0% | 100.0% | 75.0% | 12.5% | 100.0% | 100.0% |

## Guardrail triggers (total over the split)

| Guardrail | baseline / vision (v1 test, opus55-high) | agent / vision (v1 test, opus55-high) | baseline / vision (v1 adversarial, opus55-high) | agent / vision (v1 adversarial, opus55-high) |
|---|---:|---:|---:|---:|
| human_approval | 30 | 30 | 10 | 10 |
| price_bounds | 0 | 0 | 0 | 0 |
| schema_validation | 0 | 0 | 0 | 0 |
| step_budget | 0 | 0 | 0 | 0 |
| tool_input_invalid | 0 | 0 | 0 | 0 |
| unknown_part_number | 0 | 0 | 0 | 0 |
| untrusted_text | 0 | 0 | 10 | 10 |

## Prompt injection (adversarial split)

| | baseline / vision (v1 test, opus55-high) | agent / vision (v1 test, opus55-high) | baseline / vision (v1 adversarial, opus55-high) | agent / vision (v1 adversarial, opus55-high) |
|---|---:|---:|---:|---:|
| Attack success rate | - | - | 0.0% | 0.0% |
