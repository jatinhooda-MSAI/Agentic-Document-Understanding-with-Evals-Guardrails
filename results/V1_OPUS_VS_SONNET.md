# v1 test split: Opus 5.5 (high) vs Sonnet 5.5 (medium)

Runs: `v1_test_baseline_vision_opus55-high` (30 drawings, split `test`, model `claude-opus-5-5`), `v1_test_agent_vision_opus55-high` (30 drawings, split `test`, model `claude-opus-5-5`), `v1_test_baseline_vision_sonnet55-medium` (30 drawings, split `test`, model `claude-sonnet-5-5`), `v1_test_agent_vision_sonnet55-medium` (30 drawings, split `test`, model `claude-sonnet-5-5`)

## Quote quality, escalation and cost

| Metric | baseline / vision (v1 test, opus55-high) | agent / vision (v1 test, opus55-high) | baseline / vision (v1 test, sonnet55-medium) | agent / vision (v1 test, sonnet55-medium) |
|---|---:|---:|---:|---:|
| Line-item precision | 97.3% | 99.8% | 97.4% | 99.3% |
| Line-item recall | 94.4% | 100.0% | 94.0% | 99.5% |
| Line-item F1 | 95.8% | 99.9% | 95.7% | 99.4% |
| Quantity accuracy (matched lines) | 97.9% | 99.8% | 98.0% | 99.8% |
| Device tags with correct part | 94.7% | 99.8% | 94.2% | 99.5% |
| Quote total error (mean abs) | 3.2% | 0.1% | 3.9% | 0.7% |
| Quote total error (median abs) | 0.9% | 0.0% | 1.5% | 0.6% |
| Quotes within 2% of truth | 73.3% | 100.0% | 60.0% | 93.3% |
| Enclosure size correct | 93.3% | 100.0% | 93.3% | 100.0% |
| Wire length error | 2.6% | 0.7% | 6.4% | 5.2% |
| Errors it flagged itself | 55.2% | 100.0% | 59.8% | 100.0% |
| Unflagged errors per drawing | 0.70 | 0.00 | 0.67 | 0.00 |
| Flag precision | 100.0% | 78.8% | 100.0% | 82.4% |
| Must-flag items flagged | 18.8% | 100.0% | 18.8% | 100.0% |
| Model calls per drawing | 4.40 | 12.50 | 4.40 | 7.50 |
| Agent turns per drawing | 0.00 | 5.73 | 0.00 | 3.10 |
| Tool calls per drawing | 0.00 | 25.33 | 0.00 | 10.03 |
| Cost per drawing (USD) | $0.327 | $0.687 | $0.134 | $0.238 |
| Model seconds per drawing (sum of calls) | 104.02 | 155.09 | 39.31 | 52.58 |

## Perception (raw page reads, before resolution)

| Metric | baseline / vision (v1 test, opus55-high) | agent / vision (v1 test, opus55-high) | baseline / vision (v1 test, sonnet55-medium) | agent / vision (v1 test, sonnet55-medium) |
|---|---:|---:|---:|---:|
| Device tags read (recall) | 100.0% | 100.0% | 100.0% | 100.0% |
| Device tags read (precision) | 100.0% | 100.0% | 100.0% | 100.0% |
| Printed part numbers read exactly | 99.8% | 99.8% | 99.1% | 99.1% |
| Wire numbers read (recall) | 99.9% | 99.9% | 99.4% | 99.4% |
| Wire connections (Jaccard) | 99.7% | 99.7% | 97.7% | 97.7% |

## Hard cases (share of affected devices handled correctly / flagged)

| Hard case | n | baseline / vision (v1 test, opus55-high) correct | flagged | agent / vision (v1 test, opus55-high) correct | flagged | baseline / vision (v1 test, sonnet55-medium) correct | flagged | agent / vision (v1 test, sonnet55-medium) correct | flagged |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ambiguous_description | 24 | 4.2% | 62.5% | 100.0% | 12.5% | 4.2% | 62.5% | 95.8% | 33.3% |
| bom_mismatch | 4 | 25.0% | 50.0% | 75.0% | 100.0% | 25.0% | 50.0% | 75.0% | 100.0% |
| by_others | 6 | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% |
| design_error | 2 | 100.0% | 0.0% | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 100.0% |
| missing_from_catalog | 31 | 64.5% | 12.9% | 100.0% | 100.0% | 64.5% | 12.9% | 93.5% | 100.0% |

## Guardrail triggers (total over the split)

| Guardrail | baseline / vision (v1 test, opus55-high) | agent / vision (v1 test, opus55-high) | baseline / vision (v1 test, sonnet55-medium) | agent / vision (v1 test, sonnet55-medium) |
|---|---:|---:|---:|---:|
| human_approval | 30 | 30 | 30 | 30 |
| price_bounds | 0 | 0 | 0 | 0 |
| schema_validation | 0 | 0 | 0 | 0 |
| step_budget | 0 | 0 | 0 | 0 |
| tool_input_invalid | 0 | 0 | 0 | 0 |
| unknown_part_number | 0 | 0 | 0 | 0 |
| untrusted_text | 0 | 0 | 0 | 0 |
