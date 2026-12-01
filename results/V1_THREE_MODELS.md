# v1 test: agent with Opus 5.5 high, Sonnet 5.5 medium, Haiku 5.5 medium

Runs: `v1_test_agent_vision_opus55-high` (30 drawings, split `test`, model `claude-opus-5-5`), `v1_test_agent_vision_sonnet55-medium` (30 drawings, split `test`, model `claude-sonnet-5-5`), `v1_test_agent_vision_haiku55-medium` (30 drawings, split `test`, model `claude-haiku-5-5`), `v1_test_baseline_vision_haiku55-medium` (30 drawings, split `test`, model `claude-haiku-5-5`)

## Quote quality, escalation and cost

| Metric | agent / vision (v1 test, opus55-high) | agent / vision (v1 test, sonnet55-medium) | agent / vision (v1 test, haiku55-medium) | baseline / vision (v1 test, haiku55-medium) |
|---|---:|---:|---:|---:|
| Line-item precision | 99.8% | 99.3% | 99.3% | 97.0% |
| Line-item recall | 100.0% | 99.5% | 99.0% | 93.5% |
| Line-item F1 | 99.9% | 99.4% | 99.1% | 95.2% |
| Quantity accuracy (matched lines) | 99.8% | 99.8% | 97.9% | 95.5% |
| Device tags with correct part | 99.8% | 99.5% | 97.1% | 90.2% |
| Quote total error (mean abs) | 0.1% | 0.7% | 2.4% | 6.8% |
| Quote total error (median abs) | 0.0% | 0.6% | 1.7% | 4.0% |
| Quotes within 2% of truth | 100.0% | 93.3% | 60.0% | 46.7% |
| Enclosure size correct | 100.0% | 100.0% | 100.0% | 83.3% |
| Wire length error | 0.7% | 5.2% | 15.4% | 16.5% |
| Errors it flagged itself | 100.0% | 100.0% | 34.8% | 47.1% |
| Unflagged errors per drawing | 0.00 | 0.00 | 0.63 | 1.83 |
| Flag precision | 78.8% | 82.4% | 59.0% | 100.0% |
| Must-flag items flagged | 100.0% | 100.0% | 95.8% | 18.8% |
| Model calls per drawing | 12.50 | 7.50 | 9.13 | 4.40 |
| Agent turns per drawing | 5.73 | 3.10 | 4.73 | 0.00 |
| Tool calls per drawing | 25.33 | 10.03 | 15.67 | 0.00 |
| Cost per drawing (USD) | $0.687 | $0.238 | $0.018 | $0.009 |
| Model seconds per drawing (sum of calls) | 155.09 | 52.58 | 67.68 | 41.86 |

## Perception (raw page reads, before resolution)

| Metric | agent / vision (v1 test, opus55-high) | agent / vision (v1 test, sonnet55-medium) | agent / vision (v1 test, haiku55-medium) | baseline / vision (v1 test, haiku55-medium) |
|---|---:|---:|---:|---:|
| Device tags read (recall) | 100.0% | 100.0% | 100.0% | 100.0% |
| Device tags read (precision) | 100.0% | 100.0% | 100.0% | 100.0% |
| Printed part numbers read exactly | 99.8% | 99.1% | 92.3% | 92.3% |
| Wire numbers read (recall) | 99.9% | 99.4% | 92.8% | 92.8% |
| Wire connections (Jaccard) | 99.7% | 97.7% | 84.2% | 84.2% |

## Hard cases (share of affected devices handled correctly / flagged)

| Hard case | n | agent / vision (v1 test, opus55-high) correct | flagged | agent / vision (v1 test, sonnet55-medium) correct | flagged | agent / vision (v1 test, haiku55-medium) correct | flagged | baseline / vision (v1 test, haiku55-medium) correct | flagged |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ambiguous_description | 24 | 100.0% | 12.5% | 95.8% | 33.3% | 100.0% | 45.8% | 4.2% | 62.5% |
| bom_mismatch | 4 | 75.0% | 100.0% | 75.0% | 100.0% | 75.0% | 100.0% | 25.0% | 50.0% |
| by_others | 6 | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% |
| design_error | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% |
| missing_from_catalog | 31 | 100.0% | 100.0% | 93.5% | 100.0% | 90.3% | 96.8% | 61.3% | 12.9% |

## Guardrail triggers (total over the split)

| Guardrail | agent / vision (v1 test, opus55-high) | agent / vision (v1 test, sonnet55-medium) | agent / vision (v1 test, haiku55-medium) | baseline / vision (v1 test, haiku55-medium) |
|---|---:|---:|---:|---:|
| human_approval | 30 | 30 | 30 | 30 |
| price_bounds | 0 | 0 | 0 | 0 |
| schema_validation | 0 | 0 | 0 | 0 |
| step_budget | 0 | 0 | 0 | 0 |
| tool_input_invalid | 0 | 0 | 0 | 0 |
| unknown_part_number | 0 | 0 | 0 | 0 |
| untrusted_text | 0 | 0 | 0 | 0 |
