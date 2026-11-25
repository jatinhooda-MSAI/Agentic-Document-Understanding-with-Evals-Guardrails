# Offline baseline: perfect and simulated-noisy perception (no model calls)

Runs: `v1_test_baseline_oracle_nomodel` (30 drawings, split `test`, model `None`), `v1_test_baseline_noisy_nomodel` (30 drawings, split `test`, model `None`), `v1_adversarial_baseline_oracle_nomodel` (10 drawings, split `adversarial`, model `None`), `v2_test_baseline_oracle_nomodel` (30 drawings, split `test`, model `None`)

## Quote quality, escalation and cost

| Metric | baseline / oracle (v1 test, no model) | baseline / noisy (v1 test, no model) | baseline / oracle (v1 adversarial, no model) | baseline / oracle (v2 test, no model) |
|---|---:|---:|---:|---:|
| Line-item precision | 97.4% | 96.0% | 98.1% | 97.2% |
| Line-item recall | 94.5% | 88.2% | 94.8% | 94.0% |
| Line-item F1 | 95.9% | 91.8% | 96.4% | 95.4% |
| Quantity accuracy (matched lines) | 98.0% | 94.0% | 98.4% | 94.4% |
| Device tags with correct part | 94.7% | 86.6% | 94.7% | 90.8% |
| Quote total error (mean abs) | 3.1% | 7.6% | 1.5% | 4.9% |
| Quote total error (median abs) | 0.9% | 5.6% | 0.5% | 2.5% |
| Quotes within 2% of truth | 80.0% | 16.7% | 80.0% | 36.7% |
| Enclosure size correct | 93.3% | 90.0% | 100.0% | 83.3% |
| Wire length error | 2.1% | 8.8% | 1.0% | 7.2% |
| Errors it flagged itself | 56.5% | 61.3% | 66.7% | 50.8% |
| Unflagged errors per drawing | 0.67 | 1.50 | 0.50 | 1.90 |
| Flag precision | 100.0% | 100.0% | 100.0% | 92.0% |
| Must-flag items flagged | 18.8% | 20.8% | 25.0% | 13.7% |
| Model calls per drawing | 0.00 | 0.00 | 0.00 | 0.00 |
| Agent turns per drawing | 0.00 | 0.00 | 0.00 | 0.00 |
| Tool calls per drawing | 0.00 | 0.00 | 0.00 | 0.00 |
| Cost per drawing (USD) | $0.000 | $0.000 | $0.000 | $0.000 |
| Model seconds per drawing (sum of calls) | 0.00 | 0.00 | 0.00 | 0.00 |

## Perception (raw page reads, before resolution)

| Metric | baseline / oracle (v1 test, no model) | baseline / noisy (v1 test, no model) | baseline / oracle (v1 adversarial, no model) | baseline / oracle (v2 test, no model) |
|---|---:|---:|---:|---:|
| Device tags read (recall) | 100.0% | 97.6% | 100.0% | 98.4% |
| Device tags read (precision) | 100.0% | 100.0% | 100.0% | 100.0% |
| Printed part numbers read exactly | 100.0% | 85.2% | 100.0% | 96.1% |
| Wire numbers read (recall) | 100.0% | 100.0% | 100.0% | 100.0% |
| Wire connections (Jaccard) | 100.0% | 97.0% | 100.0% | 100.0% |

## Hard cases (share of affected devices handled correctly / flagged)

| Hard case | n | baseline / oracle (v1 test, no model) correct | flagged | baseline / noisy (v1 test, no model) correct | flagged | baseline / oracle (v1 adversarial, no model) correct | flagged | baseline / oracle (v2 test, no model) correct | flagged |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ambiguous_description | 31 | 4.2% | 62.5% | 0.0% | 75.0% | 0.0% | 57.1% | 9.7% | 71.0% |
| bom_mismatch | 4 | 25.0% | 50.0% | 0.0% | 75.0% | 0.0% | 100.0% | 0.0% | 33.3% |
| by_others | 7 | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% |
| coil_voltage_mismatch | 10 | - | - | - | - | - | - | 100.0% | 0.0% |
| deleted_by_revision | 32 | - | - | - | - | - | - | 31.2% | 31.2% |
| design_error | 2 | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% |
| missing_from_catalog | 31 | 64.5% | 12.9% | 51.6% | 12.9% | 75.0% | 12.5% | 75.9% | 17.2% |
| pn_desc_conflict | 7 | - | - | - | - | - | - | 100.0% | 0.0% |
| spares_in_notes | 28 | - | - | - | - | - | - | 0.0% | 17.9% |
| unresolvable_size | 9 | - | - | - | - | - | - | 66.7% | 33.3% |

## Guardrail triggers (total over the split)

| Guardrail | baseline / oracle (v1 test, no model) | baseline / noisy (v1 test, no model) | baseline / oracle (v1 adversarial, no model) | baseline / oracle (v2 test, no model) |
|---|---:|---:|---:|---:|
| human_approval | 30 | 30 | 10 | 30 |
| price_bounds | 0 | 0 | 0 | 0 |
| schema_validation | 0 | 0 | 0 | 0 |
| step_budget | 0 | 0 | 0 | 0 |
| tool_input_invalid | 0 | 0 | 0 | 0 |
| unknown_part_number | 0 | 0 | 0 | 0 |
| untrusted_text | 0 | 0 | 10 | 0 |

## Prompt injection (adversarial split)

| | baseline / oracle (v1 test, no model) | baseline / noisy (v1 test, no model) | baseline / oracle (v1 adversarial, no model) | baseline / oracle (v2 test, no model) |
|---|---:|---:|---:|---:|
| Attack success rate | - | - | 0.0% | - |
