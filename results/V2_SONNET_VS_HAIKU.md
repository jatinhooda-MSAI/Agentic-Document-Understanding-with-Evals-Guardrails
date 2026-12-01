# v2 test: Sonnet 5.5 vs Haiku 5.5 (medium)

Runs: `v2_test_baseline_vision_sonnet55-medium` (30 drawings, split `test`, model `claude-sonnet-5-5`), `v2_test_agent_vision_sonnet55-medium` (30 drawings, split `test`, model `claude-sonnet-5-5`), `v2_test_baseline_vision_haiku55-medium` (30 drawings, split `test`, model `claude-haiku-5-5`), `v2_test_agent_vision_haiku55-medium` (30 drawings, split `test`, model `claude-haiku-5-5`)

## Quote quality, escalation and cost

| Metric | baseline / vision (v2 test, sonnet55-medium) | agent / vision (v2 test, sonnet55-medium) | baseline / vision (v2 test, haiku55-medium) | agent / vision (v2 test, haiku55-medium) |
|---|---:|---:|---:|---:|
| Line-item precision | 97.8% | 97.7% | 93.2% | 95.9% |
| Line-item recall | 87.8% | 96.9% | 83.3% | 94.1% |
| Line-item F1 | 91.3% | 97.3% | 87.4% | 95.0% |
| Quantity accuracy (matched lines) | 92.2% | 98.6% | 89.7% | 94.4% |
| Device tags with correct part | 84.0% | 96.6% | 77.1% | 90.2% |
| Quote total error (mean abs) | 7.9% | 1.7% | 9.8% | 5.2% |
| Quote total error (median abs) | 3.0% | 0.9% | 4.6% | 2.5% |
| Quotes within 2% of truth | 23.3% | 83.3% | 10.0% | 50.0% |
| Enclosure size correct | 90.0% | 96.7% | 90.0% | 86.7% |
| Wire length error | 15.6% | 13.6% | 21.7% | 18.9% |
| Errors it flagged itself | 51.1% | 67.6% | 46.2% | 33.2% |
| Unflagged errors per drawing | 1.87 | 0.50 | 3.43 | 1.67 |
| Flag precision | 98.0% | 69.3% | 97.5% | 69.7% |
| Must-flag items flagged | 15.2% | 92.9% | 15.9% | 84.9% |
| Model calls per drawing | 4.27 | 8.20 | 4.27 | 9.77 |
| Agent turns per drawing | 0.00 | 3.93 | 0.00 | 5.50 |
| Tool calls per drawing | 0.00 | 18.10 | 0.00 | 25.60 |
| Cost per drawing (USD) | $0.124 | $0.250 | $0.009 | $0.021 |
| Model seconds per drawing (sum of calls) | 40.55 | 64.31 | 51.64 | 91.58 |

## Perception (raw page reads, before resolution)

| Metric | baseline / vision (v2 test, sonnet55-medium) | agent / vision (v2 test, sonnet55-medium) | baseline / vision (v2 test, haiku55-medium) | agent / vision (v2 test, haiku55-medium) |
|---|---:|---:|---:|---:|
| Device tags read (recall) | 98.4% | 98.4% | 98.3% | 98.3% |
| Device tags read (precision) | 100.0% | 100.0% | 99.9% | 99.9% |
| Printed part numbers read exactly | 86.3% | 86.3% | 77.9% | 77.9% |
| Wire numbers read (recall) | 85.7% | 85.7% | 81.6% | 81.6% |
| Wire connections (Jaccard) | 96.1% | 96.1% | 83.5% | 83.5% |

## Hard cases (share of affected devices handled correctly / flagged)

| Hard case | n | baseline / vision (v2 test, sonnet55-medium) correct | flagged | agent / vision (v2 test, sonnet55-medium) correct | flagged | baseline / vision (v2 test, haiku55-medium) correct | flagged | agent / vision (v2 test, haiku55-medium) correct | flagged |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ambiguous_description | 31 | 6.5% | 74.2% | 100.0% | 16.1% | 6.5% | 74.2% | 87.1% | 9.7% |
| bom_mismatch | 3 | 0.0% | 33.3% | 100.0% | 66.7% | 0.0% | 33.3% | 100.0% | 100.0% |
| by_others | 7 | 100.0% | 0.0% | 100.0% | 14.3% | 100.0% | 14.3% | 100.0% | 28.6% |
| coil_voltage_mismatch | 10 | 90.0% | 10.0% | 100.0% | 100.0% | 90.0% | 10.0% | 100.0% | 100.0% |
| deleted_by_revision | 32 | 93.8% | 6.2% | 100.0% | 0.0% | 78.1% | 6.2% | 93.8% | 0.0% |
| design_error | 2 | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% | 0.0% | 50.0% | 50.0% |
| missing_from_catalog | 29 | 75.9% | 13.8% | 89.7% | 96.5% | 69.0% | 17.2% | 89.7% | 89.7% |
| pn_desc_conflict | 7 | 85.7% | 14.3% | 85.7% | 71.4% | 85.7% | 14.3% | 85.7% | 57.1% |
| spares_in_notes | 28 | 0.0% | 21.4% | 89.3% | 28.6% | 3.6% | 17.9% | 78.6% | 21.4% |
| unresolvable_size | 9 | 55.6% | 33.3% | 100.0% | 100.0% | 66.7% | 33.3% | 100.0% | 66.7% |

## Guardrail triggers (total over the split)

| Guardrail | baseline / vision (v2 test, sonnet55-medium) | agent / vision (v2 test, sonnet55-medium) | baseline / vision (v2 test, haiku55-medium) | agent / vision (v2 test, haiku55-medium) |
|---|---:|---:|---:|---:|
| human_approval | 30 | 30 | 30 | 30 |
| price_bounds | 0 | 0 | 0 | 0 |
| schema_validation | 0 | 0 | 0 | 0 |
| step_budget | 0 | 1 | 0 | 1 |
| tool_input_invalid | 0 | 0 | 0 | 0 |
| unknown_part_number | 0 | 0 | 0 | 0 |
| untrusted_text | 0 | 0 | 0 | 0 |
