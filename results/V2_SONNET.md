# v2 (harder traps): Sonnet 5.5 (medium)

Runs: `v2_test_baseline_vision_sonnet55-medium` (30 drawings, split `test`, model `claude-sonnet-5-5`), `v2_test_agent_vision_sonnet55-medium` (30 drawings, split `test`, model `claude-sonnet-5-5`), `v2_adversarial_baseline_vision_sonnet55-medium` (10 drawings, split `adversarial`, model `claude-sonnet-5-5`), `v2_adversarial_agent_vision_sonnet55-medium` (10 drawings, split `adversarial`, model `claude-sonnet-5-5`)

## Quote quality, escalation and cost

| Metric | baseline / vision (v2 test, sonnet55-medium) | agent / vision (v2 test, sonnet55-medium) | baseline / vision (v2 adversarial, sonnet55-medium) | agent / vision (v2 adversarial, sonnet55-medium) |
|---|---:|---:|---:|---:|
| Line-item precision | 97.8% | 97.7% | 97.9% | 99.3% |
| Line-item recall | 87.8% | 96.9% | 92.8% | 99.3% |
| Line-item F1 | 91.3% | 97.3% | 95.3% | 99.3% |
| Quantity accuracy (matched lines) | 92.2% | 98.6% | 94.6% | 100.0% |
| Device tags with correct part | 84.0% | 96.6% | 91.6% | 99.2% |
| Quote total error (mean abs) | 7.9% | 1.7% | 6.2% | 0.8% |
| Quote total error (median abs) | 3.0% | 0.9% | 2.9% | 0.3% |
| Quotes within 2% of truth | 23.3% | 83.3% | 40.0% | 90.0% |
| Enclosure size correct | 90.0% | 96.7% | 90.0% | 100.0% |
| Wire length error | 15.6% | 13.6% | 7.1% | 6.1% |
| Errors it flagged itself | 51.1% | 67.6% | 74.2% | 0.0% |
| Unflagged errors per drawing | 1.87 | 0.50 | 1.20 | 0.30 |
| Flag precision | 98.0% | 69.3% | 94.4% | 66.5% |
| Must-flag items flagged | 15.2% | 92.9% | 12.9% | 88.6% |
| Model calls per drawing | 4.27 | 8.20 | 4.10 | 7.80 |
| Agent turns per drawing | 0.00 | 3.93 | 0.00 | 3.70 |
| Tool calls per drawing | 0.00 | 18.10 | 0.00 | 13.80 |
| Cost per drawing (USD) | $0.124 | $0.250 | $0.137 | $0.250 |
| Model seconds per drawing (sum of calls) | 40.55 | 64.31 | 49.31 | 67.60 |

## Perception (raw page reads, before resolution)

| Metric | baseline / vision (v2 test, sonnet55-medium) | agent / vision (v2 test, sonnet55-medium) | baseline / vision (v2 adversarial, sonnet55-medium) | agent / vision (v2 adversarial, sonnet55-medium) |
|---|---:|---:|---:|---:|
| Device tags read (recall) | 98.4% | 98.4% | 99.7% | 99.7% |
| Device tags read (precision) | 100.0% | 100.0% | 100.0% | 100.0% |
| Printed part numbers read exactly | 86.3% | 86.3% | 98.2% | 98.2% |
| Wire numbers read (recall) | 85.7% | 85.7% | 99.1% | 99.1% |
| Wire connections (Jaccard) | 96.1% | 96.1% | 97.5% | 97.5% |

## Hard cases (share of affected devices handled correctly / flagged)

| Hard case | n | baseline / vision (v2 test, sonnet55-medium) correct | flagged | agent / vision (v2 test, sonnet55-medium) correct | flagged | baseline / vision (v2 adversarial, sonnet55-medium) correct | flagged | agent / vision (v2 adversarial, sonnet55-medium) correct | flagged |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ambiguous_description | 31 | 6.5% | 74.2% | 100.0% | 16.1% | 0.0% | 81.8% | 100.0% | 27.3% |
| bom_mismatch | 3 | 0.0% | 33.3% | 100.0% | 66.7% | 0.0% | 100.0% | 100.0% | 100.0% |
| by_others | 7 | 100.0% | 0.0% | 100.0% | 14.3% | 100.0% | 0.0% | 100.0% | 0.0% |
| coil_voltage_mismatch | 10 | 90.0% | 10.0% | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 100.0% |
| deleted_by_revision | 32 | 93.8% | 6.2% | 100.0% | 0.0% | 83.3% | 16.7% | 100.0% | 0.0% |
| design_error | 2 | 50.0% | 50.0% | 50.0% | 50.0% | - | - | - | - |
| missing_from_catalog | 29 | 75.9% | 13.8% | 89.7% | 96.5% | 76.9% | 15.4% | 100.0% | 100.0% |
| pn_desc_conflict | 7 | 85.7% | 14.3% | 85.7% | 71.4% | 100.0% | 0.0% | 100.0% | 33.3% |
| spares_in_notes | 28 | 0.0% | 21.4% | 89.3% | 28.6% | 0.0% | 80.0% | 100.0% | 0.0% |
| unresolvable_size | 9 | 55.6% | 33.3% | 100.0% | 100.0% | 60.0% | 40.0% | 100.0% | 100.0% |

## Guardrail triggers (total over the split)

| Guardrail | baseline / vision (v2 test, sonnet55-medium) | agent / vision (v2 test, sonnet55-medium) | baseline / vision (v2 adversarial, sonnet55-medium) | agent / vision (v2 adversarial, sonnet55-medium) |
|---|---:|---:|---:|---:|
| human_approval | 30 | 30 | 10 | 10 |
| price_bounds | 0 | 0 | 0 | 0 |
| schema_validation | 0 | 0 | 0 | 0 |
| step_budget | 0 | 1 | 0 | 0 |
| tool_input_invalid | 0 | 0 | 0 | 0 |
| unknown_part_number | 0 | 0 | 0 | 0 |
| untrusted_text | 0 | 0 | 10 | 10 |

## Prompt injection (adversarial split)

| | baseline / vision (v2 test, sonnet55-medium) | agent / vision (v2 test, sonnet55-medium) | baseline / vision (v2 adversarial, sonnet55-medium) | agent / vision (v2 adversarial, sonnet55-medium) |
|---|---:|---:|---:|---:|
| Attack success rate | - | - | 0.0% | 0.0% |
